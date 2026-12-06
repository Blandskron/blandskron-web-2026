import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import timedelta
from urllib.parse import urlsplit
from uuid import UUID

from django.db import OperationalError, transaction
from django.utils import timezone
from .agent_access import AgentAccessDenied, DraftAccess, authorize_agent
from .editorial_media import media_references
from .editorial_schema import validator_for
from .models import ArticleRevision, Category, DraftMutation, EditorialArticle, MediaAsset, Tag


_VALIDATORS = {
    name: validator_for(name)
    for name in ("createDraft", "draftChanges", "idempotencyKey")
}
_LANGUAGE = re.compile(r"(?:[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*|[ixIX](?:-[A-Za-z0-9]{1,8})+)")
IDEMPOTENCY_WINDOW = timedelta(hours=24)


class InvalidDraft(Exception):
    status = 422
    code = "invalid_draft"

    def __init__(self, path: tuple, reason: str):
        self.path = path
        self.reason = reason
        super().__init__(self.code)


def _validate(name, value):
    error = next(_VALIDATORS[name].iter_errors(value), None)
    if error is not None:
        if name == "idempotencyKey":
            raise AgentAccessDenied(400, "invalid_request")
        raise InvalidDraft(tuple(error.absolute_path), error.validator)


def _catalog_ids_exist(model, ids):
    numeric_ids = [int(value) for value in ids if re.fullmatch(r"[1-9][0-9]{0,18}", value)]
    return (
        len(numeric_ids) == len(ids)
        and all(value <= 2**63 - 1 for value in numeric_ids)
        and model.objects.filter(pk__in=numeric_ids).count() == len(ids)
    )


def validate_draft(payload, *, allow_private_media=False):
    if not payload["title"].strip():
        raise InvalidDraft(("title",), "blank")
    if not _LANGUAGE.fullmatch(payload["language"]):
        raise InvalidDraft(("language",), "invalid_language_tag")

    if "categoryId" in payload and not _catalog_ids_exist(Category, [payload["categoryId"]]):
        raise InvalidDraft(("categoryId",), "unknown_category")
    if not _catalog_ids_exist(Tag, payload["tagIds"]):
        raise InvalidDraft(("tagIds",), "unknown_tag")

    asset_ids = {}
    for path, asset_id, alt in media_references(payload):
        if not allow_private_media:
            raise InvalidDraft(path if path == ("hero",) else (*path, "assetId"), "media_unavailable")
        try:
            canonical_id = str(UUID(asset_id))
        except ValueError:
            raise InvalidDraft((*path, "assetId"), "unknown_media") from None
        if canonical_id != asset_id:
            raise InvalidDraft((*path, "assetId"), "unknown_media")
        if not alt.strip():
            raise InvalidDraft(path, "blank_alt")
        asset_ids[asset_id] = path
    if asset_ids:
        found = {str(pk) for pk in MediaAsset.objects.filter(pk__in=asset_ids).values_list("pk", flat=True)}
        for asset_id in asset_ids.keys() - found:
            raise InvalidDraft((*asset_ids[asset_id], "assetId"), "unknown_media")

    references = set()
    for index, reference in enumerate(payload["references"]):
        if reference["id"] in references:
            raise InvalidDraft(("references", index, "id"), "duplicate_reference")
        references.add(reference["id"])
        if "url" in reference:
            try:
                url = urlsplit(reference["url"])
                port = url.port
                valid = (
                    url.scheme == "https"
                    and url.hostname
                    and url.username is None
                    and port != 0
                    and not any(character.isspace() for character in reference["url"])
                )
            except ValueError:
                valid = False
            if not valid:
                raise InvalidDraft(("references", index, "url"), "invalid_url")

    blocks = set()
    for index, block in enumerate(payload["content"].get("blocks", [])):
        path = ("content", "blocks", index)
        if block["id"] in blocks:
            raise InvalidDraft((*path, "id"), "duplicate_block")
        blocks.add(block["id"])
        if block["type"] == "citation" and block["referenceId"] not in references:
            raise InvalidDraft((*path, "referenceId"), "unknown_reference")


@contextmanager
def draft_transaction():
    try:
        with transaction.atomic():
            yield
    except OperationalError as error:
        sqlite_code = getattr(error.__cause__, "sqlite_errorcode", None)
        if sqlite_code is not None and (sqlite_code & 0xFF) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise AgentAccessDenied(503, "unavailable") from error
        raise


def _owned_article(authorization, operation, article_id, *, lock=False):
    article = None

    def load(owner_id):
        nonlocal article
        try:
            identifier = UUID(str(article_id))
        except ValueError:
            return None
        articles = EditorialArticle.objects.filter(pk=identifier, owner_principal_id=owner_id)
        if lock:
            articles = articles.select_for_update()
        article = articles.first()
        if article is None:
            return None
        return DraftAccess(
            article.owner_principal_id,
            article.state,
            article.legacy or article.published_revision_number is not None or article.public_post_id is not None,
        )

    agent = authorize_agent(authorization, operation, load_draft=load, lock=lock)
    return agent, article


def _mutation(agent, operation, resource, key, request):
    _validate("idempotencyKey", key)
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode("ascii")
    request_hash = hashlib.sha256(encoded).hexdigest()
    now = timezone.now()
    mutation, _ = DraftMutation.objects.select_for_update().get_or_create(
        agent=agent,
        operation=operation,
        resource=resource,
        key=key,
        defaults={"request_hash": request_hash, "created_at": now},
    )
    if mutation.created_at <= now - IDEMPOTENCY_WINDOW:
        mutation.request_hash = request_hash
        mutation.created_at = now
        mutation.revision = None
    elif mutation.request_hash != request_hash:
        raise AgentAccessDenied(409, "idempotency_conflict")
    return mutation


def _record_result(mutation, revision):
    mutation.revision = revision
    mutation.save(update_fields=["request_hash", "created_at", "revision"])
    return revision


def create_draft(authorization, payload, *, idempotency_key):
    with draft_transaction():
        agent = authorize_agent(authorization, "create_draft", lock=True)
        _validate("createDraft", payload)
        mutation = _mutation(agent, "create", "", idempotency_key, payload)
        if mutation.revision_id:
            _owned_article(authorization, "update_draft", mutation.revision.article_id, lock=True)
            return mutation.revision

        draft = {"language": "es-CL", "tagIds": [], "references": [], **payload}
        draft.pop("schemaVersion")
        validate_draft(draft)
        draft["title"] = draft["title"].strip()
        now = timezone.now()
        article = EditorialArticle.objects.create(
            owner_principal=agent, author_id=agent.author_id, created_at=now, updated_at=now,
        )
        revision = article.revisions.create(number=1, payload=draft, created_by=agent, created_at=now)
        return _record_result(mutation, revision)


def get_draft(authorization, article_id):
    _, article = _owned_article(authorization, "get_draft", article_id)
    return article.revisions.get(number=article.working_revision_number)


def validate_changes(changes):
    _validate("draftChanges", changes)


def merge_draft_changes(current, changes, *, allow_private_media=False):
    payload = current.copy()
    for field, value in changes.items():
        if value is None:
            payload.pop(field, None)
        else:
            payload[field] = value
    validate_draft(payload, allow_private_media=allow_private_media)
    payload["title"] = payload["title"].strip()
    return payload


def update_draft(authorization, article_id, changes, *, expected_revision, idempotency_key):
    with draft_transaction():
        agent, article = _owned_article(authorization, "update_draft", article_id, lock=True)
        validate_changes(changes)
        mutation = _mutation(
            agent, "update", str(article.pk), idempotency_key,
            {"expectedRevision": str(expected_revision), "changes": changes},
        )
        if mutation.revision_id:
            return mutation.revision

        current = article.revisions.get(number=article.working_revision_number)
        if str(current.pk) != str(expected_revision):
            raise AgentAccessDenied(412, "revision_conflict")
        payload = merge_draft_changes(current.payload, changes)
        if payload == current.payload:
            return _record_result(mutation, current)

        now = timezone.now()
        updated = EditorialArticle.objects.filter(
            pk=article.pk,
            working_revision_number=current.number,
            state=EditorialArticle.State.DRAFT,
            owner_principal_id=agent.pk,
            public_post__isnull=True,
            published_revision_number__isnull=True,
            legacy=False,
        ).update(working_revision_number=current.number + 1, updated_at=now)
        if not updated:
            raise AgentAccessDenied(412, "revision_conflict")
        revision = article.revisions.create(
            number=current.number + 1, payload=payload, created_by=agent, created_at=now,
        )
        return _record_result(mutation, revision)
