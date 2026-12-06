import hashlib
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .models import EditorialAgent, EditorialAgentCredential


_TOKEN = re.compile(r"bk_stg_[A-Za-z0-9_-]{43}")
_REQUIRED_GRANT = {
    "create_draft": "can_write_drafts",
    "get_draft": "can_read_drafts",
    "update_draft": "can_write_drafts",
}
MAX_CREDENTIAL_HOURS = 30 * 24


class AgentAccessDenied(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class DraftAccess:
    owner_principal_id: UUID
    state: str
    ever_published: bool


def editorial_service_enabled() -> bool:
    return bool(settings.EDITORIAL_AGENT_AUDIENCE) and (
        settings.EDITORIAL_AGENT_STAGING_ENABLED or settings.EDITORIAL_AGENT_PRODUCTION_ENABLED
    )


def staging_audience() -> str:
    if not editorial_service_enabled():
        raise AgentAccessDenied(401, "invalid_token")
    return settings.EDITORIAL_AGENT_AUDIENCE


def issue_staging_credential(
    agent: EditorialAgent, ttl_hours: int | None, *, allow_disabled: bool = False,
) -> tuple[EditorialAgentCredential, str]:
    audience = settings.EDITORIAL_AGENT_AUDIENCE if allow_disabled else staging_audience()
    if not audience:
        raise AgentAccessDenied(401, "invalid_token")
    # ``None`` issues a key that never expires; it stays valid until revoked.
    if ttl_hours is not None and not 1 <= ttl_hours <= MAX_CREDENTIAL_HOURS:
        raise ValueError("Credential lifetime is outside the allowed limit.")
    if not agent.is_active or not agent.author.is_active:
        raise AgentAccessDenied(403, "forbidden")

    token = f"bk_stg_{secrets.token_urlsafe(32)}"
    credential = EditorialAgentCredential.objects.create(
        agent=agent,
        audience=audience,
        token_digest=hashlib.sha256(token.encode("ascii")).hexdigest(),
        expires_at=None if ttl_hours is None else timezone.now() + timedelta(hours=ttl_hours),
    )
    return credential, token


def revoke_staging_credentials(credentials) -> int:
    return credentials.filter(audience=staging_audience(), revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )


def authenticate_agent(authorization: str, *, lock: bool = False) -> EditorialAgent:
    """Resolve a current staging bearer without trusting a Django session."""
    audience = staging_audience()
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not _TOKEN.fullmatch(token):
        raise AgentAccessDenied(401, "invalid_token")

    credentials = EditorialAgentCredential.objects.select_related("agent__author")
    if lock:
        credentials = credentials.select_for_update()
    credential = credentials.filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()),
        token_digest=hashlib.sha256(token.encode("ascii")).hexdigest(),
        audience=audience,
        revoked_at__isnull=True,
        agent__is_active=True,
        agent__author__is_active=True,
    ).first()
    if credential is None:
        raise AgentAccessDenied(401, "invalid_token")
    return credential.agent


def agent_can(agent: EditorialAgent, operation: str) -> bool:
    if operation == "get_editorial_context":
        return agent.can_read_drafts or agent.can_write_drafts
    grant = _REQUIRED_GRANT.get(operation)
    return grant is not None and getattr(agent, grant)


def authorize_agent(
    authorization: str,
    operation: str,
    *,
    load_draft: Callable[[UUID], DraftAccess | None] | None = None,
    lock: bool = False,
) -> EditorialAgent:
    """Authenticate the bearer and authorize one operation and its draft."""
    agent = authenticate_agent(authorization, lock=lock)
    if not agent_can(agent, operation):
        raise AgentAccessDenied(403, "forbidden")
    if operation != "create_draft":
        draft = load_draft(agent.pk) if load_draft is not None else None
        if draft is None or draft.owner_principal_id != agent.pk:
            raise AgentAccessDenied(404, "draft_not_found")
        if draft.state != "draft" or draft.ever_published:
            raise AgentAccessDenied(409, "draft_not_editable")
    return agent
