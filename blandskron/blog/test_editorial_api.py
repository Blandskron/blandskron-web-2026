import json
import re
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from jsonschema import Draft202012Validator

from .agent_access import issue_staging_credential
from .models import EditorialAgent, EditorialAgentCredential, EditorialArticle, Post


_SCHEMA = json.loads((Path(__file__).parent / "schemas" / "drafts.v1.schema.json").read_text(encoding="utf-8"))


def csrf_headers(client, url):
    return {
        "Referer": f"https://testserver{url}",
        "X-CSRFToken": client.cookies["csrftoken"].value,
    }


@override_settings(
    EDITORIAL_AGENT_STAGING_ENABLED=True,
    EDITORIAL_AGENT_AUDIENCE="https://staging.example.test/api/editorial/v1",
)
class EditorialApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.superuser = users.objects.create_superuser(username="editorial-admin", password="synthetic-test-only")
        cls.author = users.objects.create_user(username="human-author")
        cls.agent = EditorialAgent.objects.create(label="test-agent", author=cls.author)
        _, cls.token = issue_staging_credential(cls.agent, 24)
        other = EditorialAgent.objects.create(label="other-test-agent", author=cls.author)
        _, cls.other_token = issue_staging_credential(other, 24)

    def assert_definition(self, name, value):
        Draft202012Validator({**_SCHEMA, "$ref": f"#/$defs/{name}"}).validate(value)

    def post_draft(self, token=None, *, payload=None, key="testing-create-001"):
        return self.client.post(
            reverse("editorial_api:articles"),
            data=payload if payload is not None else {
                "schemaVersion": "1",
                "title": "Private HTTP draft",
                "content": {"format": "markdown", "markdown": "Synthetic writer content"},
            },
            content_type="application/json",
            secure=True,
            headers={"Authorization": f"Bearer {token or self.token}", "Idempotency-Key": key},
        )

    def patch_draft(self, url, etag, token=None, *, summary="Edited via REST", key="testing-update-001"):
        headers = {"Authorization": f"Bearer {token or self.token}", "Idempotency-Key": key}
        if etag is not None:
            headers["If-Match"] = etag
        return self.client.patch(
            url, data={"summary": summary}, content_type="application/json", secure=True, headers=headers,
        )

    def test_admin_issues_bearer_for_end_to_end_draft_flow_and_can_revoke_it(self):
        admin_client = Client(enforce_csrf_checks=True)
        admin_client.force_login(self.superuser)
        add = reverse("admin:blog_editorialagent_add")
        self.assertEqual(admin_client.get(add, secure=True).status_code, 200)
        added = admin_client.post(
            add, {"label": "panel-issued", "author": self.author.pk, "is_active": "on"},
            secure=True, headers=csrf_headers(admin_client, add),
        )
        self.assertEqual(added.status_code, 302)
        agent = EditorialAgent.objects.get(label="panel-issued")
        issue = reverse("admin:blog_editorialagent_issue_key", args=[agent.pk])
        self.assertEqual(admin_client.get(issue, secure=True).status_code, 200)
        denied = admin_client.post(issue, {"ttl_hours": 24}, secure=True, headers={"Referer": f"https://testserver{issue}"})
        self.assertEqual(denied.status_code, 403)
        self.assertFalse(EditorialAgentCredential.objects.filter(agent=agent).exists())
        issued = admin_client.post(
            issue, {"ttl_hours": 24}, secure=True, headers=csrf_headers(admin_client, issue),
        )
        self.assertEqual(issued.status_code, 200)
        self.assertIn("no-store", issued["Cache-Control"])
        token = re.search(r'id="editorial-token"[^>]*>(bk_stg_[A-Za-z0-9_-]+)</textarea>', issued.content.decode()).group(1)
        credential = EditorialAgentCredential.objects.get(agent=agent)
        self.assertNotEqual(token, credential.token_digest)
        self.assertNotContains(admin_client.get(issue, secure=True), token)

        created = self.post_draft(token)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created["Cache-Control"], "private, no-store")
        self.assert_definition("draftView", created.json())
        self.assertEqual(created.json()["authorId"], str(self.author.pk))
        url = created["Location"]
        bearer = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.get(url, secure=True, headers=bearer).json(), created.json())
        edited = self.patch_draft(url, created["ETag"], token)
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["draft"]["summary"], "Edited via REST")
        self.assert_definition("draftView", edited.json())
        unsupported = self.client.post(url.removesuffix("/draft") + "/publish", secure=True, headers=bearer)
        self.assertEqual(unsupported.status_code, 404)
        self.assertEqual(unsupported.json()["code"], "route_not_found")
        self.assertEqual(Post.objects.count(), 0)

        credentials = reverse("admin:blog_editorialagentcredential_changelist")
        self.assertNotContains(admin_client.get(credentials, secure=True), token)
        revoked = admin_client.post(
            credentials,
            {"action": "revoke_selected", "index": "0", "_selected_action": str(credential.pk)},
            secure=True, headers=csrf_headers(admin_client, credentials),
        )
        self.assertEqual(revoked.status_code, 302)
        self.assertEqual(self.client.get(url, secure=True, headers=bearer).status_code, 401)
        self.assertNotIn(token, " ".join(LogEntry.objects.values_list("change_message", flat=True)))

    def test_staff_permissions_and_bearers_do_not_grant_key_management(self):
        staff = get_user_model().objects.create_user(username="staff-editor", is_staff=True)
        staff.user_permissions.add(*Permission.objects.filter(content_type__model__in=[
            "editorialagent", "editorialagentcredential",
        ]))
        issue = reverse("admin:blog_editorialagent_issue_key", args=[self.agent.pk])
        self.assertEqual(self.client.get(issue, secure=True, headers={"Authorization": f"Bearer {self.token}"}).status_code, 302)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(issue, secure=True).status_code, 403)
        self.assertEqual(self.client.post(issue, {"ttl_hours": 24}, secure=True).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:blog_editorialagentcredential_changelist"), secure=True).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:blog_editorialagentcredential_add"), secure=True).status_code, 403)

    def test_superadmin_can_issue_and_revoke_from_credentials_when_service_is_disabled(self):
        self.assertFalse(self.superuser.user_permissions.exists())
        self.assertFalse(self.superuser.groups.exists())
        panel = Client(enforce_csrf_checks=True)
        panel.force_login(self.superuser)
        credentials = reverse("admin:blog_editorialagentcredential_changelist")
        issue = reverse("admin:blog_editorialagentcredential_add")
        with self.settings(EDITORIAL_AGENT_STAGING_ENABLED=False, EDITORIAL_AGENT_PRODUCTION_ENABLED=False):
            self.assertContains(panel.get(reverse("admin:index"), secure=True), credentials)
            self.assertContains(panel.get(credentials, secure=True), issue)
            self.assertContains(panel.get(issue, secure=True), "La conexión editorial está desactivada")
            issued = panel.post(issue, {"agent": self.agent.pk, "ttl_hours": 1}, secure=True,
                                headers=csrf_headers(panel, issue))
            self.assertContains(issued, 'id="editorial-token"')
            token = re.search(r'id="editorial-token"[^>]*>(bk_stg_[A-Za-z0-9_-]+)</textarea>', issued.content.decode()).group(1)
            credential = EditorialAgentCredential.objects.filter(agent=self.agent).latest("issued_at")
            self.assertEqual(self.post_draft(token).status_code, 401)
            revoked = panel.post(credentials, {
                "action": "revoke_selected", "_selected_action": str(credential.pk), "index": "0",
            }, secure=True, headers=csrf_headers(panel, credentials))
            self.assertEqual(revoked.status_code, 302)
            credential.refresh_from_db()
            self.assertIsNotNone(credential.revoked_at)
        self.assertEqual(self.post_draft(token).status_code, 401)

    def test_panel_offers_fixed_lifetimes_and_no_expiry(self):
        panel = self.client_class()
        panel.force_login(self.superuser)
        issue = reverse("admin:blog_editorialagentcredential_add")
        form = panel.get(issue, secure=True)
        for label in ("7 días", "15 días", "30 días", "Sin caducidad"):
            self.assertContains(form, label)
        issued = panel.post(issue, {"agent": self.agent.pk, "ttl_hours": "never"}, secure=True,
                            headers=csrf_headers(panel, issue))
        self.assertContains(issued, "No caduca")
        token = re.search(r'id="editorial-token"[^>]*>(bk_stg_[A-Za-z0-9_-]+)</textarea>', issued.content.decode()).group(1)
        credential = EditorialAgentCredential.objects.filter(agent=self.agent).latest("issued_at")
        self.assertIsNone(credential.expires_at)
        self.assertContains(panel.get(reverse("admin:blog_editorialagentcredential_changelist"), secure=True), "Sin caducidad")
        self.assertEqual(self.post_draft(token, key="testing-no-expiry-001").status_code, 201)
        rejected = panel.post(issue, {"agent": self.agent.pk, "ttl_hours": "9999"}, secure=True,
                              headers=csrf_headers(panel, issue))
        self.assertNotContains(rejected, 'id="editorial-token"')

    @override_settings(EDITORIAL_AGENT_STAGING_ENABLED=False, EDITORIAL_AGENT_AUDIENCE="")
    def test_panel_reports_missing_audience_as_configuration(self):
        self.client.force_login(self.superuser)
        issue = reverse("admin:blog_editorialagentcredential_add")
        self.assertContains(self.client.get(issue, secure=True), "EDITORIAL_AGENT_AUDIENCE")
        before = EditorialAgentCredential.objects.count()
        response = self.client.post(issue, {"agent": self.agent.pk, "ttl_hours": 1}, secure=True)
        self.assertContains(response, "Configura EDITORIAL_AGENT_AUDIENCE para emitir claves.")
        self.assertEqual(EditorialAgentCredential.objects.count(), before)

    def test_authentication_and_object_scope(self):
        created = self.post_draft()
        url = created["Location"]
        unknown = reverse("editorial_api:draft", args=[uuid4()])
        other = {"Authorization": f"Bearer {self.other_token}"}
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(url, secure=True).status_code, 401)
        for destination in (url, unknown):
            response = self.client.get(destination, secure=True, headers=other)
            self.assertEqual((response.status_code, response.json()["code"]), (404, "draft_not_found"))
        self.assertEqual(self.patch_draft(url, created["ETag"], self.other_token).status_code, 404)
        self.assertEqual(EditorialArticle.objects.count(), 1)

    def test_idempotency_preconditions_and_replay_metadata(self):
        created = self.post_draft()
        url = created["Location"]
        self.assertEqual(self.patch_draft(url, None).status_code, 428)
        self.assertEqual(self.patch_draft(url, "W/" + created["ETag"]).status_code, 400)
        edited = self.patch_draft(url, created["ETag"])
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(self.post_draft().json(), created.json())
        self.assertEqual(self.patch_draft(url, created["ETag"]).json(), edited.json())
        self.assertEqual(self.patch_draft(url, created["ETag"], summary="Different").status_code, 409)
        self.assertEqual(self.patch_draft(url, created["ETag"], key="testing-update-002").status_code, 412)

    def test_request_validation_and_problem_details(self):
        endpoint = reverse("editorial_api:articles")
        header = {"Authorization": f"Bearer {self.token}", "Idempotency-Key": "testing-create-001"}
        protected = {
            "schemaVersion": "1", "title": "Forbidden update", "state": "published",
            "content": {"format": "markdown", "markdown": "test"},
        }
        for body, content_type, status, code in (
            ("{broken", "application/json", 400, "invalid_request"),
            ('{"title":"first","title":"second"}', "application/json", 400, "invalid_request"),
            ("{}", "text/plain", 415, "unsupported_media_type"),
            (json.dumps(protected), "application/json", 422, "invalid_draft"),
        ):
            response = self.client.post(endpoint, data=body, secure=True, content_type=content_type, headers=header)
            self.assertEqual(response.status_code, status)
            self.assertEqual(response.json()["code"], code)
            self.assertEqual(response["Content-Type"], "application/problem+json")
            self.assertEqual(response["X-Request-ID"], response.json()["requestId"])
            self.assert_definition("problem", response.json())
        response = self.client.delete(endpoint, secure=True, headers=header)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "POST")
        self.assertFalse(EditorialArticle.objects.exists())

    def test_quota_is_shared_by_keys_for_one_principal(self):
        _, rotated = issue_staging_credential(self.agent, 24)
        now = timezone.now().replace(second=15, microsecond=0)
        with patch("blog.editorial_http._REQUESTS_PER_MINUTE", 1), patch("blog.editorial_http.timezone.now", return_value=now):
            created = self.post_draft()
            self.assertEqual(created.status_code, 201)
            exceeded = self.client.get(created["Location"], secure=True, headers={"Authorization": f"Bearer {rotated}"})
            self.assertEqual(exceeded.status_code, 429)
            self.assertEqual(exceeded["Retry-After"], "45")
            self.assertEqual(self.post_draft(self.other_token).status_code, 201)
        with patch("blog.editorial_http._REQUESTS_PER_MINUTE", 1), patch(
            "blog.editorial_http.timezone.now", return_value=now + timedelta(minutes=1),
        ):
            self.assertEqual(self.client.get(created["Location"], secure=True, headers={"Authorization": f"Bearer {rotated}"}).status_code, 200)
