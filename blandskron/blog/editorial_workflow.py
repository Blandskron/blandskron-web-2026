from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_slug
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone
from django.utils.text import slugify

from .drafts import draft_transaction, merge_draft_changes, validate_changes, validate_draft
from .models import EditorialArticle, EditorialDecision, Post, PublicationJob


class WorkflowConflict(Exception):
    pass


def can_manage_editorial(user):
    return user.is_active and user.is_staff and user.is_superuser


def working_revision(article):
    return article.revisions.get(number=article.working_revision_number)


def _locked_revision(actor, article_id, expected_revision):
    if not can_manage_editorial(actor):
        raise PermissionDenied
    article = EditorialArticle.objects.select_for_update().filter(pk=article_id, legacy=False).first()
    if article is None:
        raise Http404
    if article.state == EditorialArticle.State.ARCHIVED:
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
    if not can_manage_editorial(actor) or not author.is_active:
        raise PermissionDenied
    with draft_transaction():
        validate_changes(changes)
        payload = merge_draft_changes({"language": "es-CL", "tagIds": [], "references": []}, changes)
        article = EditorialArticle.objects.create(author=author)
        article.revisions.create(number=1, payload=payload, edited_by=actor)
        return article


def save_working_draft(actor, article_id, expected_revision, changes):
    with draft_transaction():
        article, current = _locked_revision(actor, article_id, expected_revision)
        validate_changes(changes)
        payload = merge_draft_changes(current.payload, changes)
        if article.published_revision_number is not None and payload.get("slug") != current.payload.get("slug"):
            raise WorkflowConflict("El slug de un artículo ya publicado es permanente.")
        if payload == current.payload:
            return current

        number = current.number + 1
        now = timezone.now()
        _advance(article, state=EditorialArticle.State.DRAFT, working_revision_number=number, updated_at=now)
        cancel_pending_publications(article, "Se guardó una revisión nueva.")
        return article.revisions.create(
            number=number, schema_version=current.schema_version, payload=payload, edited_by=actor, created_at=now,
        )


def _check_publication(article, revision):
    if not article.author_id or not article.author.is_active:
        raise WorkflowConflict("El artículo requiere un autor responsable activo.")
    payload = revision.payload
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
        article, revision = _locked_revision(actor, article_id, expected_revision)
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
        article, revision = _locked_revision(actor, article_id, expected_revision)
        post = publish_approved_revision(actor, article, revision)
        cancel_pending_publications(article, "La revisión se publicó manualmente.")
        return post


def approve_and_publish(actor, article_id, expected_revision):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision)
        if article.state == EditorialArticle.State.DRAFT:
            approve_revision(actor, article_id, revision.pk)
        return publish_revision(actor, article_id, revision.pk)


def require_approval(article, revision):
    if article.state != EditorialArticle.State.APPROVED or not revision.decisions.filter(
        action=EditorialDecision.Action.APPROVED
    ).exists():
        raise WorkflowConflict("Aprueba esta revisión antes de publicarla.")


def publish_approved_revision(actor, article, revision):
    """Project a revision while its editorial article is locked in a transaction."""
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
