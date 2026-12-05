import logging
import re
from uuid import uuid4

from django.db import OperationalError
from django.http import JsonResponse
from django.urls import path, reverse
from django.views.decorators.csrf import csrf_exempt

from .agent_access import AgentAccessDenied, agent_can, authenticate_agent
from .drafts import InvalidDraft, create_draft, get_draft, update_draft
from .editorial_context import editorial_context
from .editorial_http import (
    draft_payload, editorial_transport_allowed, problem_response, read_json, set_private_headers, use_quota, validation_errors,
)


logger = logging.getLogger("django")
_ETAG = re.compile(r'"r-([A-Za-z0-9_-]{1,64})"')


def _draft_response(revision, *, created=False):
    response = JsonResponse(draft_payload(revision), status=201 if created else 200)
    response["ETag"] = f'"r-{revision.pk}"'
    if created:
        response["Location"] = reverse("editorial_api:draft", args=[revision.article_id])
    return response


def _dispatch(request, article_id=None, *, context=False):
    request_id = uuid4().hex
    allowed = ("GET",) if context else ("POST",) if article_id is None else ("GET", "PATCH")
    agent = None
    revision = None
    try:
        if request.method not in allowed:
            response = problem_response(405, "method_not_allowed", request_id)
            response["Allow"] = ", ".join(allowed)
        elif not editorial_transport_allowed(request):
            response = problem_response(403, "forbidden", request_id)
        else:
            authorization = request.headers.get("Authorization", "")
            agent = authenticate_agent(authorization)
            retry_after = use_quota(agent)
            if retry_after is not None:
                response = problem_response(429, "rate_limited", request_id)
                response["Retry-After"] = str(retry_after)
            elif context:
                if not agent_can(agent, "get_editorial_context"):
                    raise AgentAccessDenied(403, "forbidden")
                response = JsonResponse(editorial_context())
            else:
                revision = _run_operation(request, authorization, article_id)
                response = _draft_response(revision, created=request.method == "POST")
    except AgentAccessDenied as error:
        response = problem_response(error.status, error.code, request_id)
    except InvalidDraft as error:
        response = problem_response(error.status, error.code, request_id, errors=validation_errors(error))
    except OperationalError:
        logger.warning("editorial_rest database unavailable request=%s", request_id)
        response = problem_response(503, "unavailable", request_id)
    logger.info(
        "editorial_rest request=%s principal=%s method=%s status=%s revision=%s",
        request_id, agent.pk if agent else None, request.method, response.status_code,
        revision.pk if revision else None,
    )
    return set_private_headers(response, request_id)


def _run_operation(request, authorization, article_id):
    if request.method == "GET":
        return get_draft(authorization, article_id)
    key = request.headers.get("Idempotency-Key", "")
    if request.method == "POST":
        return create_draft(authorization, read_json(request), idempotency_key=key)
    if "If-Match" not in request.headers:
        raise AgentAccessDenied(428, "precondition_required")
    match = _ETAG.fullmatch(request.headers["If-Match"])
    if match is None:
        raise AgentAccessDenied(400, "invalid_request")
    return update_draft(
        authorization, article_id, read_json(request), expected_revision=match[1], idempotency_key=key
    )


# The API authenticates exclusively via the Authorization header. Django admin uses its usual CSRF protection.
@csrf_exempt
def articles(request):
    return _dispatch(request)


@csrf_exempt
def draft(request, article_id):
    return _dispatch(request, article_id)


def context(request):
    return _dispatch(request, context=True)


@csrf_exempt
def unknown_route(request, unused=None):
    request_id = uuid4().hex
    return set_private_headers(problem_response(404, "route_not_found", request_id), request_id)


app_name = "editorial_api"
urlpatterns = [
    path("context", context, name="context"),
    path("articles", articles, name="articles"),
    path("articles/<str:article_id>/draft", draft, name="draft"),
    path("", unknown_route),
    path("<path:unused>", unknown_route),
]
