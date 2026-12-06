from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_slug
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone
from django.utils.text import slugify

from .drafts import draft_transaction, merge_draft_changes, validate_changes, validate_draft
from .editorial_media import media_references
from .editorial_permissions import (
    can_author, can_edit_article, can_edit_drafts, can_manage_editorial, can_publish, can_review, visible_articles,
)
from .models import EditorialArticle, EditorialDecision, Post, PublicationJob


class WorkflowConflict(Exception):
    pass


def working_revision(article):
    return article.revisions.get(number=article.working_revision_number)


def _locked_revision(actor, article_id, expected_revision, *, permission=can_manage_editorial, allow_archived=False):
    if not permission(actor):
        raise PermissionDenied
    article = visible_articles(actor, EditorialArticle.objects.select_for_update()).filter(pk=article_id).first()
    if article is None:
        raise Http404
    if article.state == EditorialArticle.State.ARCHIVED and not allow_archived:
        raise WorkflowConflict("El artículo está archivado.")
    revision = working_revision(article)
    if revision.pk != expected_revision:
        raise WorkflowConflict("La revisión cambió. Recarga el artículo y revisa la versión actual.")
    return article, revision


def _advance(article, **changes):
    updated = EditorialArticle.objects.filter(
        pk=article.pk, working_revision_number=article.working_revision_number, state=article.state,
    ).update(**changes)
    if not updated:
        raise WorkflowConflict("El artículo cambió. Recarga la página antes de continuar.")


def cancel_pending_publications(article, reason):
    article.publication_jobs.filter(status=PublicationJob.Status.PENDING).update(
        status=PublicationJob.Status.CANCELLED, finished_at=timezone.now(), last_error=reason,
    )


def create_human_draft(actor, author, changes):
    manages = can_manage_editorial(actor)
    if not can_author(actor) or not author.is_active or (not manages and actor.pk != author.pk):
        raise PermissionDenied
    with draft_transaction():
        validate_changes(changes)
        payload = merge_draft_changes(
            {
                "title": "", "language": "es-CL", "tagIds": [], "references": [],
                "content": {"format": "markdown", "markdown": ""},
            }, changes, allow_private_media=manages,
        )
        article = EditorialArticle.objects.create(author=author)
        article.revisions.create(number=1, payload=payload, edited_by=actor)
        return article


def save_working_draft(actor, article_id, expected_revision, changes):
    with draft_transaction():
        article, current = _locked_revision(actor, article_id, expected_revision, permission=can_edit_drafts)
        if not can_edit_article(actor, article):
            raise PermissionDenied
        validate_changes(changes)
        if not can_manage_editorial(actor):
            candidate = {**current.payload, **changes}
            if list(media_references(candidate)) != list(media_references(current.payload)):
                raise PermissionDenied
        payload = merge_draft_changes(current.payload, changes, allow_private_media=True)
        if article.published_revision_number is not None and payload.get("slug") != current.payload.get("slug"):
            raise WorkflowConflict("El slug de un artículo ya publicado es permanente.")
        if payload == current.payload:
            return current

        number = current.number + 1
        now = timezone.now()
        _advance(
            article, state=EditorialArticle.State.DRAFT, working_revision_number=number, updated_at=now,
            owner_principal_id=None if next(media_references(payload), None) else article.owner_principal_id,
        )
        cancel_pending_publications(article, "Se guardó una revisión nueva.")
        return article.revisions.create(
            number=number, schema_version=current.schema_version, payload=payload, edited_by=actor, created_at=now,
        )


def _check_publication(article, revision):
    if not article.author_id or not article.author.is_active:
        raise WorkflowConflict("El artículo requiere un autor responsable activo.")
    payload = revision.payload
    if next(media_references(payload), None):
        raise WorkflowConflict("Retira la portada y los bloques de imagen privados antes de aprobar o publicar.")
    validate_draft(payload)
    if not payload["content"]["markdown"].strip():
        raise WorkflowConflict("Añade contenido Markdown antes de aprobar la revisión.")
    if payload["content"].get("blocks"):
        raise WorkflowConflict("Incorpora los bloques especiales al Markdown antes de publicar esta revisión.")
    if article.published_revision_number is not None:
        if not article.public_post_id:
            raise WorkflowConflict("La URL pública original ya no está disponible.")
        return article.public_post.slug
    slug = payload.get("slug") or slugify(payload["title"])[:50].rstrip("-_") or f"articulo-{article.pk.hex}"
    try:
        validate_slug(slug)
    except ValidationError:
        raise WorkflowConflict("Corrige el slug del borrador antes de publicarlo.") from None
    if Post.objects.filter(slug=slug).exists():
        raise WorkflowConflict("Ese slug ya pertenece a otro artículo. Elige otro slug para el borrador.")
    return slug


def approve_revision(actor, article_id, expected_revision):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision, permission=can_review)
        if article.state == EditorialArticle.State.APPROVED:
            return revision
        if article.state != EditorialArticle.State.DRAFT:
            raise WorkflowConflict("Solo puedes aprobar un borrador pendiente.")
        _check_publication(article, revision)
        _advance(article, state=EditorialArticle.State.APPROVED, owner_principal_id=None, updated_at=timezone.now())
        EditorialDecision.objects.create(revision=revision, actor=actor, action=EditorialDecision.Action.APPROVED)
        return revision


def publish_revision(actor, article_id, expected_revision):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision, permission=can_publish)
        post = publish_approved_revision(actor, article, revision)
        cancel_pending_publications(article, "La revisión se publicó manualmente.")
        return post


def approve_and_publish(actor, article_id, expected_revision):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision)
        if article.state == EditorialArticle.State.DRAFT:
            approve_revision(actor, article_id, revision.pk)
        return publish_revision(actor, article_id, revision.pk)


def archive_publication(actor, article_id, expected_revision):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision)
        post = article.public_post
        if not post or post.withdrawn_at is not None:
            raise WorkflowConflict("Solo puedes archivar una publicación visible.")

        now = timezone.now()
        _advance(article, state=EditorialArticle.State.ARCHIVED, owner_principal_id=None, updated_at=now)
        post.withdrawn_at = now
        post.save(update_fields=["withdrawn_at"])
        cancel_pending_publications(article, "Se archivó la publicación.")
        EditorialDecision.objects.create(revision=revision, actor=actor, action=EditorialDecision.Action.ARCHIVED)


def restore_as_draft(actor, article_id, expected_revision):
    with draft_transaction():
        article, current = _locked_revision(actor, article_id, expected_revision, allow_archived=True)
        if article.state != EditorialArticle.State.ARCHIVED:
            raise WorkflowConflict("Solo puedes restaurar un artículo archivado.")

        post = article.public_post
        published = article.revisions.filter(number=article.published_revision_number).first()
        if not post or post.withdrawn_at is None or published is None:
            raise WorkflowConflict("La publicación archivada no está disponible para restaurar.")

        number = current.number + 1
        now = timezone.now()
        _advance(article, state=EditorialArticle.State.DRAFT, working_revision_number=number, updated_at=now)
        restored = article.revisions.create(
            number=number, schema_version=published.schema_version, payload={**published.payload, "slug": post.slug},
            edited_by=actor, created_at=now,
        )
        EditorialDecision.objects.create(revision=restored, actor=actor, action=EditorialDecision.Action.RESTORED)
        return restored


def require_approval(article, revision):
    if article.state != EditorialArticle.State.APPROVED or not revision.decisions.filter(
        action=EditorialDecision.Action.APPROVED
    ).exists():
        raise WorkflowConflict("Aprueba esta revisión antes de publicarla.")


def publish_approved_revision(actor, article, revision):
    """Project a revision while its editorial article is locked in a transaction."""
    if not can_publish(actor):
        raise PermissionDenied
    if revision.article_id != article.pk or revision.number != article.working_revision_number:
        raise WorkflowConflict("Solo se puede publicar la revisión de trabajo aprobada.")
    if article.state == EditorialArticle.State.PUBLISHED and article.published_revision_number == revision.number:
        if article.public_post_id:
            return article.public_post
        raise WorkflowConflict("La URL pública original ya no está disponible.")
    require_approval(article, revision)

    slug = _check_publication(article, revision)
    post = article.public_post if article.public_post_id else Post(slug=slug)
    payload = revision.payload
    post.author_id = article.author_id
    post.title = payload["title"]
    post.summary = payload.get("summary", "")
    post.content = payload["content"]["markdown"]
    post.category_id = payload.get("categoryId")
    post.withdrawn_at = None
    try:
        with transaction.atomic():
            post.save()
    except IntegrityError:
        if Post.objects.filter(slug=slug).exclude(pk=post.pk).exists():
            raise WorkflowConflict("Ese slug ya pertenece a otro artículo. Elige otro slug para el borrador.") from None
        raise
    post.tags.set(payload["tagIds"])
    _advance(
        article,
        state=EditorialArticle.State.PUBLISHED,
        published_revision_number=revision.number,
        public_post_id=post.pk,
        updated_at=timezone.now(),
    )
    EditorialDecision.objects.create(revision=revision, actor=actor, action=EditorialDecision.Action.PUBLISHED)
    return post
