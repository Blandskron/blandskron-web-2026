import base64
import json
import logging
import re
from uuid import uuid4

from django.db import OperationalError
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .agent_access import AgentAccessDenied, agent_can, authenticate_agent
from .drafts import InvalidDraft, create_draft, get_draft, update_draft
from .editorial_context import editorial_context
from .editorial_http import (
    draft_payload,
    editorial_transport_allowed,
    problem_payload,
    problem_response,
    read_json,
    set_private_headers,
    use_quota,
    validation_errors,
)
from .editorial_schema import schema_for, validator_for


logger = logging.getLogger("django")
MODERN_VERSION = "2026-07-28"
LEGACY_VERSION = "2025-11-25"
_VERSIONS = [MODERN_VERSION, LEGACY_VERSION]
_META = "io.modelcontextprotocol/"
_INFO = {"name": "blandskron-editorial", "version": "1.0.0"}
_INSTRUCTIONS = (
    "Usa estas herramientas solo para tus borradores privados en Blandskron. "
    "Antes de redactar, consulta get_editorial_context para usar la guía, la plantilla y la taxonomía. "
    "Redacta en Markdown, verifica y atribuye fuentes primarias y registra la asistencia de IA. "
    "Usa una clave de idempotencia nueva para cada cambio distinto y conserva revisionId para editar. "
    "La aprobación y la publicación corresponden al superadministrador en el panel."
)
_TOOLS = {
    "get_editorial_context": ("mcpGetEditorialContext", "Lee la guía, la plantilla Markdown y los IDs de categorías y etiquetas."),
    "create_draft": ("mcpCreateDraft", "Crea un borrador privado. Proporciona draft e idempotencyKey."),
    "get_draft": ("mcpGetDraft", "Lee la revisión actual de uno de tus borradores por articleId."),
    "update_draft": ("mcpUpdateDraft", "Edita un borrador propio con expectedRevision e idempotencyKey."),
}
_INPUTS = {name: validator_for(definition) for name, (definition, _) in _TOOLS.items()}
_OUTPUT = schema_for("draftView")
_CONTEXT_OUTPUT = schema_for("editorialContext")


class RpcError(Exception):
    def __init__(self, code, message, status=400, data=None):
        self.code = code
        self.message = message
        self.status = status
        self.data = data
        super().__init__(message)


def _tool_catalog(agent):
    for name, (_, description) in _TOOLS.items():
        if agent_can(agent, name):
            yield {
                "name": name,
                "description": description,
                "inputSchema": _INPUTS[name].schema,
                "outputSchema": _CONTEXT_OUTPUT if name == "get_editorial_context" else _OUTPUT,
                "annotations": {"readOnlyHint": name in ("get_draft", "get_editorial_context"), "openWorldHint": False},
            }


def _rpc_result(request_id, result, version):
    if version == MODERN_VERSION:
        result = {"resultType": "complete", "_meta": {f"{_META}serverInfo": _INFO}, **result}
    response = JsonResponse({"jsonrpc": "2.0", "id": request_id, "result": result})
    response["MCP-Protocol-Version"] = version
    return response


def _rpc_error(request_id, error):
    detail = {"code": error.code, "message": error.message}
    if error.data is not None:
        detail["data"] = error.data
    return JsonResponse({"jsonrpc": "2.0", "id": request_id, "error": detail}, status=error.status)


def _validate_message(message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        raise RpcError(-32600, "Invalid Request")
    method = message.get("method")
    if not isinstance(method, str) or not method:
        raise RpcError(-32600, "Invalid Request")
    if "id" not in message and method.startswith("notifications/"):
        return None
    if type(message.get("id")) not in (int, str):
        raise RpcError(-32600, "Invalid Request")
    params = message.get("params", {})
    if not isinstance(params, dict):
        raise RpcError(-32602, "Invalid params")
    return method, params


def _decoded_header(header):
    if header.startswith("=?base64?") and header.endswith("?="):
        try:
            return base64.b64decode(header[9:-2], validate=True).decode("utf-8")
        except ValueError:
            return None
    if header == header.strip() and re.fullmatch(r"[	 -~]+", header):
        return header
    return None


def _protocol_version(request, method, params):
    version = request.headers.get("MCP-Protocol-Version")
    metadata = params.get("_meta", {})
    if not isinstance(metadata, dict):
        raise RpcError(-32602, "Invalid params")
    body_version = metadata.get(f"{_META}protocolVersion")
    if version is not None and version not in _VERSIONS:
        raise RpcError(-32022, "Unsupported protocol version", data={"supported": _VERSIONS, "requested": version})
    if version == MODERN_VERSION:
        if body_version != version or request.headers.get("Mcp-Method") != method:
            raise RpcError(-32020, "Header mismatch")
        if method in ("tools/call", "prompts/get", "resources/read"):
            name = params.get("uri" if method == "resources/read" else "name")
            decoded = _decoded_header(request.headers.get("Mcp-Name", ""))
            if not isinstance(name, str) or decoded != name:
                raise RpcError(-32020, "Header mismatch")
        if any(header.lower().startswith("mcp-param-") for header in request.headers):
            raise RpcError(-32020, "Unexpected tool parameter header")
        if not isinstance(metadata.get(f"{_META}clientCapabilities"), dict):
            raise RpcError(-32602, "Invalid client capabilities")
        if f"{_META}clientInfo" in metadata and not _implementation(metadata[f"{_META}clientInfo"]):
            raise RpcError(-32602, "Invalid client information")
        return version
    if body_version is not None or "Mcp-Method" in request.headers or "Mcp-Name" in request.headers:
        raise RpcError(-32020, "Header mismatch")
    if version is None and method != "initialize":
        raise RpcError(-32020, "Missing MCP-Protocol-Version")
    return LEGACY_VERSION


def _implementation(value):
    return isinstance(value, dict) and all(isinstance(value.get(key), str) for key in ("name", "version"))


def _tool_error(status, code, request_id, *, errors=None):
    problem = problem_payload(status, code, request_id, errors=errors)
    return {"isError": True, "content": [{"type": "text", "text": json.dumps(problem, ensure_ascii=False)}]}


def _call_tool(agent, authorization, params, request_id):
    name = params.get("name")
    if not isinstance(name, str) or name not in _TOOLS:
        raise RpcError(-32602, "Unknown tool", status=200)
    if not agent_can(agent, name):
        return _tool_error(403, "forbidden", request_id)

    args = params.get("arguments", {})
    invalid = next(_INPUTS[name].iter_errors(args), None)
    if invalid is not None:
        return _tool_error(
            422, "invalid_draft", request_id,
            errors=validation_errors(InvalidDraft(tuple(invalid.absolute_path), invalid.validator)),
        )
    try:
        if name == "get_editorial_context":
            payload = editorial_context()
        elif name == "create_draft":
            revision = create_draft(authorization, args["draft"], idempotency_key=args["idempotencyKey"])
        elif name == "get_draft":
            revision = get_draft(authorization, args["articleId"])
        else:
            revision = update_draft(
                authorization, args["articleId"], args["changes"],
                expected_revision=args["expectedRevision"], idempotency_key=args["idempotencyKey"],
            )
        if name != "get_editorial_context":
            payload = draft_payload(revision)
    except InvalidDraft as invalid:
        return _tool_error(invalid.status, invalid.code, request_id, errors=validation_errors(invalid))
    except AgentAccessDenied as denied:
        if denied.status in (401, 503):
            raise
        return _tool_error(denied.status, denied.code, request_id)

    return {
        "structuredContent": payload,
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
    }


def _run_method(version, method, params, agent, authorization, request_id):
    capabilities = {"tools": {}}
    if version == LEGACY_VERSION and method == "initialize":
        if (
            not isinstance(params.get("protocolVersion"), str)
            or not isinstance(params.get("capabilities"), dict)
            or not _implementation(params.get("clientInfo"))
        ):
            raise RpcError(-32602, "Invalid initialize parameters")
        return {"protocolVersion": version, "capabilities": capabilities, "serverInfo": _INFO, "instructions": _INSTRUCTIONS}
    if version == MODERN_VERSION and method == "server/discover":
        return {
            "supportedVersions": _VERSIONS, "capabilities": capabilities, "instructions": _INSTRUCTIONS,
            "ttlMs": 0, "cacheScope": "private",
        }
    if version == LEGACY_VERSION and method == "ping":
        return {}
    if method == "tools/list":
        if "cursor" in params:
            raise RpcError(-32602, "Invalid cursor")
        result = {"tools": list(_tool_catalog(agent))}
        if version == MODERN_VERSION:
            result.update(ttlMs=0, cacheScope="private")
        return result
    if method == "tools/call":
        return _call_tool(agent, authorization, params, request_id)
    raise RpcError(-32601, "Method not found", status=404 if version == MODERN_VERSION else 200)


def _receive(request, authorization, agent, request_id):
    if not request.accepts("application/json"):
        return problem_response(406, "not_acceptable", request_id)
    rpc_id = None
    try:
        try:
            message = read_json(request)
        except AgentAccessDenied as error:
            if error.status == 400:
                raise RpcError(-32700, "Parse error") from None
            raise
        if isinstance(message, dict) and type(message.get("id")) in (int, str):
            rpc_id = message["id"]
        validated = _validate_message(message)
        if validated is None:
            # There are no server-side sessions, subscriptions, or pending calls to update.
            return HttpResponse(status=202)
        method, params = validated
        version = _protocol_version(request, method, params)
        result = _run_method(version, method, params, agent, authorization, request_id)
    except RpcError as error:
        return _rpc_error(rpc_id, error)
    return _rpc_result(rpc_id, result, version)


# Credentials are explicit bearer headers; no Django session is used by this endpoint.
@csrf_exempt
def mcp_endpoint(request):
    request_id = uuid4().hex
    agent = None
    origin = request.headers.get("Origin")
    try:
        if not editorial_transport_allowed(request) or (origin is not None and origin != f"{request.scheme}://{request.get_host()}"):
            response = problem_response(403, "forbidden", request_id)
        elif request.method != "POST":
            response = problem_response(405, "method_not_allowed", request_id)
            response["Allow"] = "POST"
        else:
            authorization = request.headers.get("Authorization", "")
            agent = authenticate_agent(authorization)
            retry_after = use_quota(agent)
            if retry_after is None:
                response = _receive(request, authorization, agent, request_id)
            else:
                response = problem_response(429, "rate_limited", request_id)
                response["Retry-After"] = str(retry_after)
    except AgentAccessDenied as error:
        response = problem_response(error.status, error.code, request_id)
    except OperationalError:
        logger.warning("editorial_mcp database unavailable request=%s", request_id)
        response = problem_response(503, "unavailable", request_id)
    logger.info("editorial_mcp request=%s principal=%s status=%s", request_id, agent.pk if agent else None, response.status_code)
    return set_private_headers(response, request_id)
