from urllib.parse import urlsplit

from django.conf import settings
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_safe

from .agent_access import AgentAccessDenied, staging_audience
from .editorial_context import editorial_writing_guide
from .editorial_mcp import LEGACY_VERSION, MODERN_VERSION
from .editorial_schema import schema_for


def editorial_origin(request):
    try:
        audience = urlsplit(staging_audience())
    except AgentAccessDenied:
        return request.build_absolute_uri("/").rstrip("/")
    return f"{audience.scheme}://{audience.netloc}"


@require_safe
def agent_manifest(request):
    origin = editorial_origin(request)
    enabled = bool(settings.EDITORIAL_AGENT_AUDIENCE) and (
        settings.EDITORIAL_AGENT_STAGING_ENABLED or settings.EDITORIAL_AGENT_PRODUCTION_ENABLED
    )
    return JsonResponse({
        "name": "Blandskron Editorial",
        "available": enabled,
        "authentication": {"type": "bearer", "header": "Authorization", "format": "Bearer <clave>"},
        "mcp": {
            "url": origin + reverse("editorial_mcp"),
            "transport": "streamable-http",
            "protocolVersions": [MODERN_VERSION, LEGACY_VERSION],
            "contextTool": "get_editorial_context",
            "createTool": "create_draft",
            "editTool": "update_draft",
        },
        "rest": {
            "contextUrl": origin + reverse("editorial_api:context"),
            "createUrl": origin + reverse("editorial_api:articles"),
            "createMethod": "POST",
            "draftUrlTemplate": origin + reverse("editorial_api:draft", args=["{articleId}"]).replace(
                "%7BarticleId%7D", "{articleId}",
            ),
            "updateMethod": "PATCH",
            "createHeaders": ["Idempotency-Key"],
            "updateHeaders": ["Idempotency-Key", "If-Match"],
        },
        "draftSchema": request.build_absolute_uri(reverse("editorial_draft_schema")),
        "review": "La credencial permite trabajar con borradores propios. El responsable aprueba y publica desde el panel.",
        **editorial_writing_guide(),
    })


@require_safe
def draft_schema(request):
    return JsonResponse(schema_for("createDraft"), content_type="application/schema+json")
