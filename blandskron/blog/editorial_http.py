import json
from ipaddress import ip_address
from urllib.parse import urlsplit

from django.conf import settings
from django.db.models import F, Q
from django.http import JsonResponse
from django.http.request import UnreadablePostError
from django.utils import timezone
from django.utils.cache import patch_vary_headers

from .agent_access import AgentAccessDenied
from .models import EditorialAgent


_MAX_BODY_BYTES = 2_500_000
_REQUESTS_PER_MINUTE = 60


def editorial_transport_allowed(request):
    audience = urlsplit(settings.EDITORIAL_AGENT_AUDIENCE)
    if request.is_secure():
        return not settings.EDITORIAL_AGENT_PRODUCTION_ENABLED or request.get_host().lower() == audience.netloc.lower()
    if not settings.DEBUG or not settings.EDITORIAL_AGENT_ALLOW_LOCAL_HTTP:
        return False
    try:
        peer = ip_address(request.META.get("REMOTE_ADDR", ""))
    except ValueError:
        return False
    return (
        peer.is_loopback and audience.scheme == "http"
        and audience.hostname in {"localhost", "127.0.0.1", "::1"}
        and request.get_host().lower() == audience.netloc.lower()
    )


_TITLES = {
    400: "Solicitud inválida",
    401: "Se requiere una credencial válida",
    403: "Operación prohibida",
    404: "Recurso no encontrado",
    405: "Método no permitido",
    406: "La respuesta debe admitir JSON",
    409: "Conflicto editorial",
    412: "La revisión ya cambió",
    415: "Formato de solicitud no admitido",
    422: "Borrador inválido",
    428: "Se requiere If-Match",
    429: "Límite de solicitudes alcanzado",
    503: "Servicio temporalmente indisponible",
}


def _json_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("Invalid JSON constant")


def read_json(request):
    if request.content_type != "application/json":
        raise AgentAccessDenied(415, "unsupported_media_type")
    try:
        body = request.read(_MAX_BODY_BYTES + 1)
        if len(body) > _MAX_BODY_BYTES:
            raise ValueError("Request body too large")
        return json.loads(body.decode("utf-8"), object_pairs_hook=_json_object, parse_constant=_reject_constant)
    except (ValueError, RecursionError, UnreadablePostError):
        raise AgentAccessDenied(400, "invalid_request") from None


def problem_payload(status, code, request_id, *, errors=None):
    body = {
        "type": f"tag:blandskron.com,2026:editorial/{code}",
        "title": _TITLES[status],
        "status": status,
        "code": code,
        "requestId": request_id,
    }
    if errors is not None:
        body["errors"] = errors
    return body


def problem_response(status, code, request_id, *, errors=None):
    body = problem_payload(status, code, request_id, errors=errors)
    response = JsonResponse(body, status=status, content_type="application/problem+json")
    if status == 401:
        response["WWW-Authenticate"] = 'Bearer realm="blandskron-editorial"'
    if status == 503:
        response["Retry-After"] = "1"
    return response


def set_private_headers(response, request_id):
    response["Cache-Control"] = "private, no-store"
    response["X-Request-ID"] = request_id
    patch_vary_headers(response, ("Authorization",))
    return response


def draft_payload(revision):
    article = revision.article
    return {
        "schemaVersion": revision.schema_version,
        "articleId": str(article.pk),
        "revisionId": str(revision.pk),
        "revisionNumber": revision.number,
        "state": "draft",
        "authorId": str(article.author_id),
        "createdAt": article.created_at.isoformat(),
        "updatedAt": revision.created_at.isoformat(),
        "draft": revision.payload,
    }


def validation_errors(error):
    pointer = "".join(f"/{str(segment).replace('~', '~0').replace('/', '~1')}" for segment in error.path)
    return [{"path": pointer, "code": error.reason}]


def use_quota(agent):
    now = timezone.now()
    window = now.replace(second=0, microsecond=0)
    account = EditorialAgent.objects.filter(pk=agent.pk)
    if account.filter(Q(rest_rate_window__lt=window) | Q(rest_rate_window__isnull=True)).update(
        rest_rate_window=window, rest_rate_count=1
    ):
        return None
    if account.filter(rest_rate_window__gte=window, rest_rate_count__lt=_REQUESTS_PER_MINUTE).update(
        rest_rate_count=F("rest_rate_count") + 1
    ):
        return None
    return 60 - now.second
