from dataclasses import dataclass
from datetime import timedelta
from io import StringIO
from unittest.mock import Mock
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.http import JsonResponse
from django.test import TestCase, override_settings
from django.urls import path, reverse
from django.utils import timezone

from blandskron.urls import urlpatterns as site_patterns

from .agent_access import AgentAccessDenied, DraftAccess, authorize_agent, issue_staging_credential
from .models import EditorialAgent, EditorialAgentCredential, Post


@dataclass
class ProbeDraft:
    access: DraftAccess
    author_id: int
    title: str


_probe_drafts = {}


def agent_probe(request, operation, draft_id=None):
    # This adapter and its draft data only exist under the test URLconf.
    def load_draft(owner_id):
        draft = _probe_drafts.get(draft_id)
        if draft is not None and draft.access.owner_principal_id == owner_id:
            return draft.access
        return None

    try:
        agent = authorize_agent(
            request.headers.get("Authorization", ""),
            operation,
            load_draft=load_draft,
        )
    except AgentAccessDenied as error:
        response = JsonResponse({"code": error.code}, status=error.status)
        if error.status == 401:
            response["WWW-Authenticate"] = "Bearer"
        return response

    if operation == "create_draft":
        draft_id = uuid4()
        _probe_drafts[draft_id] = ProbeDraft(
            DraftAccess(agent.pk, "draft", False), agent.author_id, "Original"
        )
    draft = _probe_drafts[draft_id]
    if operation == "update_draft":
        draft.title = "Edited"
    return JsonResponse(
        {"id": str(draft_id), "title": draft.title, "authorId": draft.author_id},
        status=201 if operation == "create_draft" else 200,
    )


urlpatterns = [
    path("_test/editorial/<str:operation>/", agent_probe),
    path("_test/editorial/<str:operation>/<uuid:draft_id>/", agent_probe),
    *site_patterns,
]


@override_settings(
    ROOT_URLCONF=__name__,
    EDITORIAL_AGENT_STAGING_ENABLED=True,
    EDITORIAL_AGENT_AUDIENCE="https://staging.example.test/api/editorial/v1",
)
class EditorialAgentAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.author = user_model.objects.create_user(username="staging-author")
        cls.agent = EditorialAgent.objects.create(label="staging-agent", author=cls.author)
        cls.other_agent = EditorialAgent.objects.create(label="another-agent", author=cls.author)
        cls.credential, cls.token = issue_staging_credential(cls.agent, 24)
        _, cls.other_token = issue_staging_credential(cls.other_agent, 24)

    def setUp(self):
        self.addCleanup(_probe_drafts.clear)

    def request_probe(self, operation, draft_id=None, *, token=None, method="post"):
        url = f"/_test/editorial/{operation}/"
        if draft_id is not None:
            url += f"{draft_id}/"
        token = self.token if token is None else token
        return getattr(self.client, method)(url, secure=True, headers={"Authorization": f"Bearer {token}"})

    def test_create_read_and_edit_owned_draft(self):
        created = self.request_probe("create_draft")
        self.assertEqual(created.status_code, 201)
        draft = created.json()
        self.assertEqual(draft["authorId"], self.author.pk)
        self.assertEqual(self.request_probe("get_draft", draft["id"], method="get").json(), draft)
        edited = self.request_probe("update_draft", draft["id"], method="patch")
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json(), {**draft, "title": "Edited"})
        self.assertFalse(Post.objects.exists())

    def test_equal_grants_do_not_reveal_another_agents_draft(self):
        draft = self.request_probe("create_draft").json()
        for operation, method in (("get_draft", "get"), ("update_draft", "patch")):
            with self.subTest(operation=operation):
                denied = self.request_probe(operation, draft["id"], token=self.other_token, method=method)
                missing = self.request_probe(operation, uuid4(), token=self.other_token, method=method)
                self.assertEqual(denied.status_code, 404)
                self.assertEqual(denied.json(), missing.json())
        self.assertEqual(self.request_probe("get_draft", draft["id"], method="get").json(), draft)

    def test_blocked_and_previously_published_drafts_cannot_be_edited(self):
        for state, ever_published in (("in_review", False), ("draft", True)):
            with self.subTest(state=state, ever_published=ever_published):
                draft_id = uuid4()
                _probe_drafts[draft_id] = ProbeDraft(
                    DraftAccess(self.agent.pk, state, ever_published), self.author.pk, "Original"
                )
                response = self.request_probe("update_draft", draft_id, method="patch")
                self.assertEqual((response.status_code, response.json()["code"]), (409, "draft_not_editable"))
                self.assertEqual(_probe_drafts[draft_id].title, "Original")

    def test_all_other_operations_including_publication_are_denied_before_loading_a_draft(self):
        draft = self.request_probe("create_draft").json()
        for operation in (
            "publish_article", "schedule_publication", "submit_for_review", "approve_article",
            "archive_article", "restore_article", "delete_draft", "create_user", "unknown",
        ):
            with self.subTest(operation=operation):
                response = self.request_probe(operation, draft["id"])
                self.assertEqual((response.status_code, response.json()["code"]), (403, "forbidden"))
        load_draft = Mock()
        with self.assertRaises(AgentAccessDenied):
            authorize_agent(f"Bearer {self.token}", "publish_article", load_draft=load_draft)
        load_draft.assert_not_called()
        self.assertEqual(self.request_probe("get_draft", draft["id"], method="get").json(), draft)
        self.assertFalse(Post.objects.exists())

    def test_bearer_does_not_grant_access_to_real_django_admin(self):
        response = self.client.get(
            reverse("admin:blog_post_add"),
            secure=True,
            headers={"Authorization": f"Bearer {self.token}"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response["Location"])

    def test_revocation_takes_effect_on_next_request(self):
        draft = self.request_probe("create_draft").json()
        for _ in range(2):
            call_command("editorial_agent", "revoke", str(self.credential.pk), stdout=StringIO())
        for operation, draft_id in (
            ("create_draft", None), ("get_draft", draft["id"]), ("update_draft", draft["id"]),
        ):
            with self.subTest(operation=operation):
                response = self.request_probe(operation, draft_id)
                self.assertEqual((response.status_code, response.json()["code"]), (401, "invalid_token"))
        self.assertIsNotNone(EditorialAgentCredential.objects.get(pk=self.credential.pk).revoked_at)

    def test_invalid_expired_and_cross_audience_credentials_are_denied(self):
        response = self.client.post("/_test/editorial/create_draft/", secure=True)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response["WWW-Authenticate"], "Bearer")
        self.assertEqual(self.request_probe("create_draft", token="bogus").status_code, 401)
        with self.settings(EDITORIAL_AGENT_AUDIENCE="https://other-stage.example.test"):
            self.assertEqual(self.request_probe("create_draft").status_code, 401)
        with self.settings(EDITORIAL_AGENT_STAGING_ENABLED=False):
            self.assertEqual(self.request_probe("create_draft").status_code, 401)
            with self.assertRaises(CommandError):
                call_command("editorial_agent", "issue", "disabled", "--author-id", str(self.author.pk))
        EditorialAgentCredential.objects.filter(pk=self.credential.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(self.request_probe("create_draft").status_code, 401)

    def test_grant_changes_and_deactivation_apply_to_current_tokens(self):
        draft = self.request_probe("create_draft").json()
        EditorialAgent.objects.filter(pk=self.agent.pk).update(can_write_drafts=False)
        self.assertEqual(self.request_probe("create_draft").status_code, 403)
        self.assertEqual(self.request_probe("update_draft", draft["id"], method="patch").status_code, 403)
        self.assertEqual(self.request_probe("get_draft", draft["id"], method="get").status_code, 200)
        EditorialAgent.objects.filter(pk=self.agent.pk).update(can_read_drafts=False)
        self.assertEqual(self.request_probe("get_draft", draft["id"], method="get").status_code, 403)
        EditorialAgent.objects.filter(pk=self.agent.pk).update(is_active=False)
        self.assertEqual(self.request_probe("create_draft").status_code, 401)
        get_user_model().objects.filter(pk=self.author.pk).update(is_active=False)
        self.assertEqual(self.request_probe("create_draft", token=self.other_token).status_code, 401)

    def test_operator_can_issue_a_token_without_storing_its_plaintext(self):
        output, metadata = StringIO(), StringIO()
        call_command(
            "editorial_agent", "issue", "issued-for-test", "--author-id", str(self.author.pk),
            "--ttl-hours", "1", stdout=output, stderr=metadata,
        )
        token = output.getvalue().strip()
        credential = EditorialAgentCredential.objects.get(agent__label="issued-for-test")
        self.assertNotIn(token, credential.token_digest)
        self.assertNotIn(token, metadata.getvalue())
        self.assertIn(str(credential.pk), metadata.getvalue())
        self.assertEqual(self.request_probe("create_draft", token=token).status_code, 201)

    def test_owner_chooses_a_lifetime_up_to_thirty_days_or_no_expiry(self):
        _, month_token = issue_staging_credential(self.agent, 30 * 24)
        month = EditorialAgentCredential.objects.latest("issued_at")
        self.assertAlmostEqual(month.expires_at - month.issued_at, timedelta(days=30), delta=timedelta(seconds=5))
        self.assertEqual(self.request_probe("create_draft", token=month_token).status_code, 201)
        with self.assertRaises(ValueError):
            issue_staging_credential(self.agent, 30 * 24 + 1)

        output, metadata = StringIO(), StringIO()
        call_command(
            "editorial_agent", "issue", "trusted-agent", "--author-id", str(self.author.pk),
            "--no-expiry", stdout=output, stderr=metadata,
        )
        token = output.getvalue().strip()
        credential = EditorialAgentCredential.objects.get(agent__label="trusted-agent")
        self.assertIsNone(credential.expires_at)
        self.assertIn("expires never", metadata.getvalue())
        self.assertEqual(self.request_probe("create_draft", token=token).status_code, 201)
        with self.assertRaises(CommandError):
            call_command(
                "editorial_agent", "issue", "trusted-agent", "--author-id", str(self.author.pk),
                "--ttl-hours", "721", stdout=StringIO(), stderr=StringIO(),
            )
        EditorialAgentCredential.objects.filter(pk=credential.pk).update(revoked_at=timezone.now())
        self.assertEqual(self.request_probe("create_draft", token=token).status_code, 401)
