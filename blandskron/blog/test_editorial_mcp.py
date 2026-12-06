import base64
import json
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from jsonschema import Draft202012Validator

from .agent_access import issue_staging_credential, revoke_staging_credentials
from .editorial_mcp import LEGACY_VERSION, MODERN_VERSION
from .editorial_schedule import SANTIAGO
from .editorial_workflow import save_working_draft
from .models import (
    ArticleRevision, Category, EditorialAgent, EditorialAgentCredential, EditorialDecision, MediaAsset, Post,
    PublicationJob, Tag,
)


TOOL_NAMES = ["get_editorial_context", "create_draft", "get_draft", "update_draft"]
DRAFT = {
    "schemaVersion": "1",
    "title": "Private MCP article",
    "slug": "mcp-private-article",
    "content": {"format": "markdown", "markdown": "Unpublished text."},
}
KEY = "mcp-create-test-0001"
UPDATE_KEY = "mcp-update-test-0001"


@override_settings(
    EDITORIAL_AGENT_STAGING_ENABLED=True,
    EDITORIAL_AGENT_AUDIENCE="https://staging.example.test/api/editorial/v1",
)
class EditorialMcpTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = get_user_model().objects.create_user(username="mcp-author")
        cls.agent = EditorialAgent.objects.create(label="mcp-agent", author=author)
        cls.credential, cls.token = issue_staging_credential(cls.agent, 24)
        other = EditorialAgent.objects.create(label="different-agent", author=author)
        _, cls.other_token = issue_staging_credential(other, 24)

    def request_rpc(self, method, params=None, *, version=MODERN_VERSION, token=None, headers=None, secure=True):
        token = self.token if token is None else token
        request_headers = {"Accept": "application/json, text/event-stream"}
        if token:
            request_headers["Authorization"] = f"Bearer {token}"
        params = {} if params is None else params.copy()
        if version is not None:
            request_headers["MCP-Protocol-Version"] = version
        if version == MODERN_VERSION:
            params["_meta"] = {
                "io.modelcontextprotocol/protocolVersion": MODERN_VERSION,
                "io.modelcontextprotocol/clientCapabilities": {},
            }
            request_headers["Mcp-Method"] = method
            if method == "tools/call":
                request_headers["Mcp-Name"] = params.get("name", "")
        return self.client.post(
            reverse("editorial_mcp"),
            data={"jsonrpc": "2.0", "id": 7, "method": method, "params": params},
            content_type="application/json",
            headers={**request_headers, **(headers or {})},
            secure=secure,
        )

    def call(self, name, args, **options):
        return self.request_rpc("tools/call", {"name": name, "arguments": args}, **options)

    def result(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        body = response.json()
        self.assertEqual((body["jsonrpc"], body["id"]), ("2.0", 7))
        return body["result"]

    def tool_problem(self, response, status, code):
        result = self.result(response)
        self.assertTrue(result["isError"])
        self.assertNotIn("structuredContent", result)
        problem = json.loads(result["content"][0]["text"])
        self.assertEqual((problem["status"], problem["code"]), (status, code))

    def test_modern_discovery_list_and_matching_local_schemas(self):
        result = self.result(self.request_rpc("server/discover"))
        self.assertEqual(result["supportedVersions"], [MODERN_VERSION, LEGACY_VERSION])
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(result["resultType"], "complete")
        self.assertIn("io.modelcontextprotocol/serverInfo", result["_meta"])
        result = self.result(self.request_rpc("tools/list"))
        self.assertEqual([tool["name"] for tool in result["tools"]], TOOL_NAMES)
        self.assertEqual([tool["annotations"]["readOnlyHint"] for tool in result["tools"]], [True, False, True, False])
        create = result["tools"][1]
        args = {"draft": DRAFT, "idempotencyKey": KEY}
        Draft202012Validator.check_schema(create["inputSchema"])
        Draft202012Validator(create["inputSchema"]).validate(args)
        created = self.result(self.call("create_draft", args))
        self.assertEqual(created["resultType"], "complete")
        Draft202012Validator(create["outputSchema"]).validate(created["structuredContent"])
        self.assertEqual(json.loads(created["content"][0]["text"]), created["structuredContent"])

    def test_editorial_context_exposes_template_and_valid_taxonomy_ids(self):
        category = Category.objects.create(name="Documentation", slug="documentation")
        tag = Tag.objects.create(name="Editorial example")
        metadata = self.result(self.request_rpc("tools/list"))["tools"][0]
        result = self.result(self.call("get_editorial_context", {}))["structuredContent"]
        Draft202012Validator(metadata["outputSchema"]).validate(result)
        self.assertIn({"id": str(category.pk), "slug": category.slug, "name": category.name}, result["categories"])
        self.assertIn({"id": str(tag.pk), "slug": tag.slug, "name": tag.name}, result["tags"])
        rest = self.client.get(reverse("editorial_api:context"), secure=True, headers={
            "Authorization": f"Bearer {self.token}",
        })
        self.assertEqual((rest.status_code, rest.json()), (200, result))
        self.assertEqual(rest["Cache-Control"], "private, no-store")
        draft = {
            **result["draftTemplate"], "title": "Classified editorial example",
            "categoryId": str(category.pk), "tagIds": [str(tag.pk)],
        }
        saved = self.result(self.call("create_draft", {"draft": draft, "idempotencyKey": KEY}))["structuredContent"]
        self.assertEqual(saved["draft"]["categoryId"], str(category.pk))
        self.assertEqual(saved["draft"]["tagIds"], [str(tag.pk)])
        EditorialAgent.objects.filter(pk=self.agent.pk).update(can_read_drafts=False, can_write_drafts=False)
        self.tool_problem(self.call("get_editorial_context", {}), 403, "forbidden")
        self.assertEqual(self.client.get(reverse("editorial_api:context"), secure=True, headers={
            "Authorization": f"Bearer {self.token}",
        }).status_code, 403)

    @override_settings(
        DEBUG=True, EDITORIAL_AGENT_ALLOW_LOCAL_HTTP=True,
        EDITORIAL_AGENT_AUDIENCE="http://127.0.0.1:8001/api/editorial/v1",
        ALLOWED_HOSTS=["127.0.0.1"],
    )
    def test_local_agent_can_discover_and_write_over_loopback_only(self):
        host = "127.0.0.1:8001"
        origin = f"http://{host}"
        manifest = self.client.get(reverse("editorial_manifest"), HTTP_HOST=host).json()
        self.assertTrue(manifest["available"])
        self.assertEqual(manifest["mcp"]["url"], f"{origin}/mcp")
        self.assertEqual(manifest["rest"]["contextUrl"], f"{origin}/api/editorial/v1/context")
        self.assertIn("{articleId}", manifest["rest"]["draftUrlTemplate"])
        self.assertNotIn("blandskron-panel", str(manifest))
        self.assertContains(self.client.get(reverse("llms_txt"), HTTP_HOST=host), reverse("editorial_manifest"))
        _, token = issue_staging_credential(self.agent, 1)
        response = self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}, token=token, secure=False, headers={
            "Host": host, "Origin": origin,
        })
        self.assertEqual(self.result(response)["structuredContent"]["revisionNumber"], 1)
        rest = self.client.get(
            reverse("editorial_api:context"), HTTP_HOST=host, REMOTE_ADDR="192.0.2.1",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(rest.status_code, 403)

    def test_legacy_initialize_followed_by_list_write_and_read(self):
        initialized = self.result(self.request_rpc("initialize", {
            "protocolVersion": LEGACY_VERSION, "capabilities": {}, "clientInfo": {"name": "test", "version": "1"},
        }, version=None))
        self.assertEqual(initialized["protocolVersion"], LEGACY_VERSION)
        self.assertNotIn("resultType", initialized)
        notification = self.client.post(
            reverse("editorial_mcp"),
            data={"jsonrpc": "2.0", "method": "notifications/initialized"},
            content_type="application/json", headers={"Authorization": f"Bearer {self.token}"},
            secure=True,
        )
        self.assertEqual((notification.status_code, notification.content), (202, b""))
        self.assertEqual(
            [tool["name"] for tool in self.result(self.request_rpc("tools/list", version=LEGACY_VERSION))["tools"]],
            TOOL_NAMES,
        )
        result = self.result(self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}, version=LEGACY_VERSION))
        self.assertNotIn("resultType", result)
        original = result["structuredContent"]
        edited = self.result(self.call("update_draft", {
            "articleId": original["articleId"], "expectedRevision": original["revisionId"],
            "idempotencyKey": UPDATE_KEY, "changes": {"summary": "Private edit"},
        }, version=LEGACY_VERSION))["structuredContent"]
        self.assertEqual(edited["revisionNumber"], 2)
        read = self.result(self.call("get_draft", {"articleId": original["articleId"]}, version=LEGACY_VERSION))
        self.assertEqual(read["structuredContent"], edited)
        self.assertEqual(self.client.get("/blog/mcp-private-article/").status_code, 404)
        self.assertFalse(Post.objects.exists())

    def test_mcp_and_rest_share_revisions_and_idempotency(self):
        created = self.result(self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}))["structuredContent"]
        rest = self.client.post(
            reverse("editorial_api:articles"), data=DRAFT, content_type="application/json", secure=True,
            headers={"Authorization": f"Bearer {self.token}", "Idempotency-Key": KEY},
        )
        self.assertEqual((rest.status_code, rest.json()), (201, created))
        args = {
            "articleId": created["articleId"], "expectedRevision": created["revisionId"],
            "idempotencyKey": UPDATE_KEY, "changes": {"title": "Revised title"},
        }
        edited = self.result(self.call("update_draft", args))["structuredContent"]
        replay = self.client.patch(
            rest["Location"], data=args["changes"], content_type="application/json", secure=True,
            headers={"Authorization": f"Bearer {self.token}", "Idempotency-Key": UPDATE_KEY, "If-Match": rest["ETag"]},
        )
        self.assertEqual((replay.status_code, replay.json()), (200, edited))
        self.tool_problem(self.call("update_draft", {**args, "idempotencyKey": "new-mcp-edit-0001"}), 412, "revision_conflict")
        self.tool_problem(self.call("update_draft", {**args, "changes": {"title": "Different"}}), 409, "idempotency_conflict")
        self.assertEqual(ArticleRevision.objects.count(), 2)

    def test_mcp_revision_reaches_publication_only_through_admin_and_worker(self):
        created = self.result(self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}))["structuredContent"]
        article_id = created["articleId"]
        edited = self.result(self.call("update_draft", {
            "articleId": article_id,
            "expectedRevision": created["revisionId"],
            "idempotencyKey": UPDATE_KEY,
            "changes": {"content": {"format": "markdown", "markdown": "Reviewed MCP body."}},
        }))["structuredContent"]
        public_url = reverse("blog:post_detail", args=[DRAFT["slug"]])
        self.assertEqual(self.client.get(public_url).status_code, 404)
        self.assertEqual(self.call("publish_article", {"articleId": article_id}).json()["error"]["code"], -32602)

        owner = get_user_model().objects.create_superuser(username="e2e-publisher")
        self.client.force_login(owner)
        panel = reverse("admin:blog_editorialarticle_change", args=[article_id])
        revision = {"expected_revision": edited["revisionId"]}
        self.assertEqual(self.client.post(panel, {**revision, "operation": "approve"}, secure=True).status_code, 302)
        due = (timezone.now().astimezone(SANTIAGO) + timedelta(days=2)).replace(
            hour=12, minute=0, second=0, microsecond=0,
        )
        self.assertEqual(self.client.post(panel, {
            **revision, "operation": "schedule", "due_at": due.strftime("%Y-%m-%dT%H:%M"),
        }, secure=True).status_code, 302)
        self.tool_problem(self.call("get_draft", {"articleId": article_id}), 404, "draft_not_found")
        self.assertEqual(self.client.get(public_url).status_code, 404)

        with patch("django.utils.timezone.now", return_value=due):
            for _ in range(2):
                call_command("publish_due_articles", verbosity=0)
        self.assertContains(self.client.get(public_url), "Reviewed MCP body.")
        self.assertContains(self.client.get(reverse("blog:rss_feed")), public_url)
        self.assertEqual(Post.objects.filter(slug=DRAFT["slug"]).count(), 1)
        self.assertEqual(EditorialDecision.objects.filter(
            revision_id=edited["revisionId"], action=EditorialDecision.Action.PUBLISHED, actor=owner,
        ).count(), 1)
        self.assertEqual(PublicationJob.objects.get(article_id=article_id).status, PublicationJob.Status.COMPLETED)

    def test_agent_cannot_attach_private_media_or_read_a_revision_with_private_media(self):
        actor = get_user_model().objects.create_superuser(username="media-editor")
        asset = MediaAsset.objects.create(label="Private test asset", image=b"", width=1, height=1, created_by=actor)
        changes = {"hero": {"assetId": str(asset.pk), "alt": "Portada privada"}}
        self.tool_problem(self.call("create_draft", {"draft": {**DRAFT, **changes}, "idempotencyKey": KEY}), 422, "invalid_draft")
        created = self.result(self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}))["structuredContent"]
        article_id = created["articleId"]
        original = ArticleRevision.objects.get(article_id=article_id)
        save_working_draft(actor, article_id, original.pk, changes)
        self.tool_problem(self.call("get_draft", {"articleId": article_id}), 404, "draft_not_found")

    def test_foreign_drafts_and_publication_are_denied(self):
        created = self.result(self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}))["structuredContent"]
        for article_id in (created["articleId"], str(uuid4())):
            self.tool_problem(self.call("get_draft", {"articleId": article_id}, token=self.other_token), 404, "draft_not_found")
        args = {
            "articleId": created["articleId"], "expectedRevision": created["revisionId"],
            "idempotencyKey": UPDATE_KEY, "changes": {"title": "Unauthorized"},
        }
        self.tool_problem(self.call("update_draft", args, token=self.other_token), 404, "draft_not_found")
        self.tool_problem(self.call("update_draft", {**args, "changes": {"state": "published"}}), 422, "invalid_draft")
        self.assertEqual(self.call("publish_article", {"articleId": created["articleId"]}).json()["error"]["code"], -32602)
        self.assertEqual(self.call("schedule_publication", {"articleId": created["articleId"]}).json()["error"]["code"], -32602)
        self.assertEqual(ArticleRevision.objects.count(), 1)
        self.assertFalse(Post.objects.exists())

    def test_authentication_and_current_grants_also_gate_discovery(self):
        self.assertEqual(self.request_rpc("server/discover", token="").status_code, 401)
        EditorialAgent.objects.filter(pk=self.agent.pk).update(can_write_drafts=False)
        tools = self.result(self.request_rpc("tools/list"))["tools"]
        self.assertEqual([tool["name"] for tool in tools], ["get_editorial_context", "get_draft"])
        self.tool_problem(self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}), 403, "forbidden")
        revoke_staging_credentials(EditorialAgentCredential.objects.filter(pk=self.credential.pk))
        self.assertEqual(self.request_rpc("tools/list").status_code, 401)
        self.assertEqual(self.call("get_draft", {"articleId": str(uuid4())}).status_code, 401)

    def test_invalid_origins_methods_and_modern_header_mismatches(self):
        self.assertEqual(self.request_rpc("tools/list", headers={"Origin": "https://outside.example.test"}).status_code, 403)
        self.assertEqual(self.request_rpc("tools/list", secure=False).status_code, 403)
        response = self.client.get(reverse("editorial_mcp"), secure=True)
        self.assertEqual((response.status_code, response["Allow"]), (405, "POST"))
        invalid = self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}, headers={"Mcp-Name": "get_draft"})
        self.assertEqual((invalid.status_code, invalid.json()["error"]["code"]), (400, -32020))
        self.assertFalse(ArticleRevision.objects.exists())
        encoded = base64.b64encode(b"create_draft").decode()
        valid = self.call("create_draft", {"draft": DRAFT, "idempotencyKey": KEY}, headers={
            "Mcp-Name": f"=?base64?{encoded}?=", "Origin": "https://testserver",
        })
        self.assertEqual(valid.status_code, 200)
        unsupported = self.request_rpc("tools/list", version="1900-01-01")
        self.assertEqual((unsupported.status_code, unsupported.json()["error"]["code"]), (400, -32022))
        unknown = self.request_rpc("article/publish")
        self.assertEqual((unknown.status_code, unknown.json()["error"]["code"]), (404, -32601))

    def test_missing_id_cannot_execute_a_write_and_quota_is_shared_with_rest(self):
        no_id = self.client.post(
            reverse("editorial_mcp"),
            data={"jsonrpc": "2.0", "method": "tools/call", "params": {
                "name": "create_draft", "arguments": {"draft": DRAFT, "idempotencyKey": KEY},
            }},
            content_type="application/json", secure=True,
            headers={"Authorization": f"Bearer {self.token}", "MCP-Protocol-Version": LEGACY_VERSION},
        )
        self.assertEqual((no_id.status_code, no_id.json()["error"]["code"]), (400, -32600))
        self.assertFalse(ArticleRevision.objects.exists())

        now = timezone.now() + timedelta(minutes=1)
        with patch("blog.editorial_http._REQUESTS_PER_MINUTE", 1), patch("blog.editorial_http.timezone.now", return_value=now):
            self.assertEqual(self.request_rpc("tools/list").status_code, 200)
            rest = self.client.post(
                reverse("editorial_api:articles"), data=DRAFT, content_type="application/json", secure=True,
                headers={"Authorization": f"Bearer {self.token}", "Idempotency-Key": KEY},
            )
            self.assertEqual(rest.status_code, 429)
            self.assertIn("Retry-After", rest)
