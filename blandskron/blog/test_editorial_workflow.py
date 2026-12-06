from datetime import UTC, datetime, timedelta
from io import BytesIO, StringIO
from json import dumps
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .agent_access import issue_staging_credential
from .editorial_admin import ScheduleForm
from .editorial_schedule import MAX_ATTEMPTS, SANTIAGO
from .editorial_workflow import WorkflowConflict, create_human_draft, publish_approved_revision, save_working_draft
from .models import Category, EditorialAgent, EditorialArticle, EditorialDecision, MediaAsset, Post, PublicationJob, Tag


@override_settings(
    EDITORIAL_AGENT_STAGING_ENABLED=True,
    EDITORIAL_AGENT_AUDIENCE="https://staging.example.test/api/editorial/v1",
)
class EditorialWorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.owner = users.objects.create_superuser(username="publishing-owner", password="synthetic-test-only")
        cls.author = users.objects.create_user(username="responsible-author")
        cls.staff = users.objects.create_user(username="staff-editor", is_staff=True)
        cls.staff.user_permissions.add(*Permission.objects.filter(
            codename__in=("add_editorialarticle", "change_editorialarticle", "view_editorialarticle", "delete_editorialarticle"),
        ))
        cls.tag = Tag.objects.create(name="Editorial technology")
        cls.category = Category.objects.create(name="Editorial category", slug="editorial-category")
        agent = EditorialAgent.objects.create(label="source-agent", author=cls.author)
        _, cls.token = issue_staging_credential(agent, 24)

    def setUp(self):
        self.panel = Client(enforce_csrf_checks=True)
        self.panel.force_login(self.owner)

    def draft(self, **overrides):
        result = self.client.post(
            reverse("editorial_api:articles"),
            data={
                "schemaVersion": "1",
                "title": "Private source title",
                "slug": "agent-draft-url",
                "content": {"format": "markdown", "markdown": "## Original private body"},
                "categoryId": str(self.category.pk),
                "tagIds": [str(self.tag.pk)],
                **overrides,
            },
            content_type="application/json",
            secure=True,
            headers={"Authorization": f"Bearer {self.token}", "Idempotency-Key": "workspace-create-0001"},
        )
        self.assertEqual(result.status_code, 201)
        return EditorialArticle.objects.get(pk=result.json()["articleId"]), result["Location"], result["ETag"]

    def workspace(self, article):
        return reverse("admin:blog_editorialarticle_change", args=[article.pk])

    def preview(self, revision, article=None):
        return reverse("admin:blog_editorialarticle_preview", args=[article or revision.article_id, revision.pk])

    def action(self, article, operation, revision, **data):
        url = self.workspace(article)
        self.panel.get(url, secure=True)
        return self.panel.post(
            url,
            {"operation": operation, "expected_revision": str(revision.pk), **data},
            secure=True,
            headers={
                "Referer": f"https://testserver{url}",
                "X-CSRFToken": self.panel.cookies["csrftoken"].value,
            },
        )

    def edit(self, article, revision, **overrides):
        return self.action(
            article, "save", revision, **{
                "title": "Human-reviewed title",
                "summary": "Reviewed summary",
                "slug": "agent-draft-url",
                "language": "es-CL",
                "markdown": "## Human-reviewed body",
                "category": self.category.pk,
                "tags": [self.tag.pk],
                **overrides,
            },
        )

    def schedule(self, article, revision, due):
        local = due.astimezone(SANTIAGO)
        return self.action(
            article, "schedule", revision, due_at=local.strftime("%Y-%m-%dT%H:%M"),
            occurrence="second" if local.fold else "first",
        )

    def run_worker(self, now):
        output = StringIO()
        with patch("django.utils.timezone.now", return_value=now):
            call_command("publish_due_articles", stdout=output)
        return output.getvalue()

    def grant_role(self, user, role):
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        user.groups.add(Group.objects.get(name=f"Editorial · {role}"))
        return user

    def test_guest_author_only_manages_own_human_drafts(self):
        guest = self.grant_role(self.author, "Autor invitado")
        agent_article, _, _ = self.draft()
        unrelated = create_human_draft(self.owner, self.owner, {"title": "Otro borrador humano"})
        agent_revision = agent_article.revisions.get()
        self.panel.force_login(guest)
        add_url = reverse("admin:blog_editorialarticle_add")
        self.assertNotContains(self.panel.get(add_url, secure=True), "Catálogo de medios privados")
        created = self.panel.post(add_url, {
            "author": self.owner.pk, "title": "Borrador de invitado", "language": "es-CL", "markdown": "Texto propio",
        }, secure=True, headers={
            "Referer": f"https://testserver{add_url}", "X-CSRFToken": self.panel.cookies["csrftoken"].value,
        })
        self.assertEqual(created.status_code, 302)
        article = EditorialArticle.objects.exclude(pk__in=[agent_article.pk, unrelated.pk]).get()
        revision = article.revisions.get()
        self.assertEqual((article.author_id, revision.edited_by_id), (guest.pk, guest.pk))
        listing = self.panel.get(reverse("admin:blog_editorialarticle_changelist"), secure=True)
        self.assertContains(listing, "Borrador de invitado")
        self.assertNotContains(listing, "Otro borrador humano")
        self.assertNotContains(listing, "Private source title")
        self.assertEqual(self.panel.get(self.workspace(agent_article), secure=True).status_code, 404)
        self.assertEqual(self.panel.get(self.preview(agent_revision), secure=True).status_code, 404)
        self.assertEqual(self.panel.get(self.workspace(unrelated), secure=True).status_code, 404)
        self.assertEqual(self.edit(article, revision).status_code, 302)
        second = article.revisions.get(number=2)
        self.assertEqual(self.action(article, "approve", second).status_code, 403)
        self.assertEqual(self.action(article, "publish", second).status_code, 403)
        with self.assertRaises(PermissionDenied):
            create_human_draft(guest, self.owner, {"title": "Autor ajeno"})

    def test_reviewer_and_publisher_do_distinct_work_through_the_panel(self):
        users = get_user_model()
        reviewer = self.grant_role(users.objects.create_user(username="reviewer"), "Revisor")
        publisher = self.grant_role(users.objects.create_user(username="publisher"), "Publicador")
        article, api_url, _ = self.draft()
        first = article.revisions.get()
        self.panel.force_login(publisher)
        self.assertEqual(self.panel.get(self.workspace(article), secure=True).status_code, 404)
        self.panel.force_login(reviewer)
        self.assertEqual(self.panel.get(reverse("admin:blog_editorialarticle_add"), secure=True).status_code, 403)
        self.assertContains(self.panel.get(self.workspace(article), secure=True), 'value="approve"')
        self.assertNotContains(self.panel.get(self.workspace(article), secure=True), 'value="approve_publish"')
        self.assertEqual(self.edit(article, first).status_code, 302)
        second = article.revisions.get(number=2)
        self.assertEqual(self.action(article, "approve_publish", second).status_code, 403)
        self.assertEqual(self.action(article, "approve", second).status_code, 302)
        self.assertEqual(self.action(article, "publish", second).status_code, 403)
        self.assertEqual(self.client.get(api_url, secure=True, headers={"Authorization": f"Bearer {self.token}"}).status_code, 404)

        self.panel.force_login(publisher)
        response = self.panel.get(self.workspace(article), secure=True)
        self.assertContains(response, 'value="publish"')
        self.assertNotContains(response, 'value="save"')
        self.assertNotContains(response, first.payload["title"])
        self.assertEqual(self.panel.get(self.preview(first), secure=True).status_code, 404)
        self.assertEqual(self.panel.get(self.preview(second), secure=True).status_code, 200)
        self.assertEqual(self.action(article, "approve", second).status_code, 403)
        self.assertEqual(self.action(article, "archive", second).status_code, 403)
        self.assertEqual(self.panel.get(reverse("admin:blog_mediaasset_changelist"), secure=True).status_code, 403)
        with self.assertRaises(PermissionDenied):
            save_working_draft(publisher, article.pk, second.pk, {"title": "Edición improcedente"})
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, second, due).status_code, 302)
        job = article.publication_jobs.get()
        self.assertEqual(self.action(article, "cancel_schedule", second, job_id=job.pk).status_code, 302)
        self.assertEqual(self.schedule(article, second, due).status_code, 302)
        self.assertIn("Publicadas 1", self.run_worker(due))
        self.assertIn("Publicadas 0", self.run_worker(due))
        self.assertContains(self.client.get("/blog/agent-draft-url/"), "Human-reviewed body")
        self.assertEqual(second.decisions.get(action=EditorialDecision.Action.APPROVED).actor, reviewer)
        self.assertEqual(second.decisions.get(action=EditorialDecision.Action.PUBLISHED).actor, publisher)

    def test_worker_cancels_when_publisher_loses_the_group(self):
        publisher = self.grant_role(get_user_model().objects.create_user(username="temporary-publisher"), "Publicador")
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        self.panel.force_login(publisher)
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, revision, due).status_code, 302)
        publisher.groups.clear()
        self.assertEqual(self.panel.get(self.workspace(article), secure=True).status_code, 403)
        self.assertIn("Canceladas 1", self.run_worker(due))
        self.assertEqual(article.publication_jobs.get().status, PublicationJob.Status.CANCELLED)
        self.assertFalse(Post.objects.exists())
        self.grant_role(publisher, "Publicador")
        self.assertEqual(self.action(article, "publish", revision).status_code, 302)
        self.assertEqual(revision.decisions.get(action=EditorialDecision.Action.PUBLISHED).actor, publisher)

    def test_scheduled_retry_rolls_back_projection_and_publishes_once(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        public_url = "/blog/agent-draft-url/"
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, revision, due).status_code, 409)
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        self.assertEqual(self.schedule(article, revision, due - timedelta(days=3)).status_code, 409)
        for _ in range(2):
            self.assertEqual(self.schedule(article, revision, due).status_code, 302)
        job = article.publication_jobs.get()
        self.assertEqual(job.due_at, due)
        self.assertContains(self.panel.get(self.workspace(article), secure=True), "Fecha y hora de Santiago")
        self.assertIn("Publicadas 0", self.run_worker(due - timedelta(seconds=1)))
        self.assertEqual(self.client.get(public_url).status_code, 404)

        def fail_after_projection(*args):
            publish_approved_revision(*args)
            raise OperationalError("temporary test failure")

        with patch("blog.editorial_schedule.publish_approved_revision", side_effect=fail_after_projection):
            self.assertIn("Reintentos 1", self.run_worker(due))
        job.refresh_from_db()
        article.refresh_from_db()
        self.assertEqual((job.status, job.attempts), (PublicationJob.Status.PENDING, 1))
        self.assertEqual(job.next_attempt_at, due + timedelta(minutes=1))
        self.assertEqual(article.state, EditorialArticle.State.APPROVED)
        self.assertFalse(Post.objects.exists())
        self.assertFalse(revision.decisions.filter(action=EditorialDecision.Action.PUBLISHED).exists())
        self.assertNotContains(self.client.get(reverse("sitemap_xml")), public_url)
        self.assertIn("Publicadas 0", self.run_worker(due + timedelta(seconds=30)))
        self.assertIn("Publicadas 1", self.run_worker(job.next_attempt_at))
        for _ in range(2):
            self.assertIn("Publicadas 0", self.run_worker(job.next_attempt_at))
        job.refresh_from_db()
        article.refresh_from_db()
        self.assertEqual((job.status, job.attempts), (PublicationJob.Status.COMPLETED, 2))
        self.assertEqual(article.published_revision_number, revision.number)
        self.assertEqual(Post.objects.count(), 1)
        self.assertEqual(revision.decisions.get(action=EditorialDecision.Action.PUBLISHED).actor, self.owner)
        self.assertContains(self.client.get(public_url), "Original private body")
        self.assertContains(self.client.get(reverse("sitemap_xml")), f"{public_url}</loc>")

    def test_rescheduling_cancellation_and_new_revision_keep_public_url(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        self.assertEqual(self.action(article, "publish", revision).status_code, 302)
        article.refresh_from_db()
        public_id = article.public_post_id
        self.assertEqual(self.edit(article, revision).status_code, 302)
        revision = article.revisions.get(number=2)
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, revision, due).status_code, 302)
        old_job = article.publication_jobs.get()
        later = due + timedelta(hours=1)
        self.assertEqual(self.schedule(article, revision, later).status_code, 302)
        job = article.publication_jobs.get(status=PublicationJob.Status.PENDING)
        self.assertEqual(self.action(article, "cancel_schedule", revision, job_id=old_job.pk).status_code, 409)
        self.assertEqual(self.action(article, "cancel_schedule", revision, job_id=job.pk).status_code, 302)
        self.assertIn("Publicadas 0", self.run_worker(later))
        self.assertEqual(self.schedule(article, revision, later).status_code, 302)
        self.assertEqual(self.edit(article, revision, title="Final human title").status_code, 302)
        self.assertFalse(article.publication_jobs.filter(status=PublicationJob.Status.PENDING).exists())
        public_url = "/blog/agent-draft-url/"
        self.assertContains(self.client.get(public_url), "Original private body")
        latest = article.revisions.get(number=3)
        self.assertEqual(self.action(article, "approve", latest).status_code, 302)
        self.assertEqual(self.schedule(article, latest, later).status_code, 302)
        self.assertIn("Publicadas 1", self.run_worker(later))
        self.assertEqual(Post.objects.get().pk, public_id)
        self.assertContains(self.client.get(public_url), "Final human title")

    def test_archive_withdraws_publication_and_restores_latest_public_version_as_private(self):
        article, api_url, etag = self.draft()
        first = article.revisions.get()
        self.assertEqual(self.action(article, "approve_publish", first).status_code, 302)
        article.refresh_from_db()
        post = article.public_post
        public_url = reverse("blog:post_detail", args=[post.slug])
        blog_url = reverse("blog:blog_list")
        query = {"q": post.title, "category": self.category.slug, "tag": self.tag.slug}
        discovery = [reverse(name) for name in ("sitemap_xml", "blog:rss_feed", "blog:atom_feed")]
        for url in discovery:
            self.assertContains(self.client.get(url), public_url)
        self.assertContains(self.client.get(blog_url, query), f'href="{public_url}"')

        self.assertEqual(self.edit(article, first).status_code, 302)
        second = article.revisions.get(number=2)
        self.assertEqual(self.action(article, "approve", second).status_code, 302)
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, second, due).status_code, 302)
        self.assertEqual(self.action(article, "archive", first).status_code, 409)
        self.assertEqual(self.action(article, "archive", second).status_code, 302)
        self.assertEqual(self.action(article, "archive", second).status_code, 409)
        self.assertEqual(article.publication_jobs.get().status, PublicationJob.Status.CANCELLED)
        article.refresh_from_db()
        post.refresh_from_db()
        self.assertEqual(article.state, EditorialArticle.State.ARCHIVED)
        self.assertIsNotNone(post.withdrawn_at)
        self.assertEqual(second.decisions.get(action=EditorialDecision.Action.ARCHIVED).actor, self.owner)
        self.assertIn("Publicadas 0", self.run_worker(due))
        self.assertEqual(self.client.get(public_url).status_code, 404)
        self.assertNotContains(self.client.get(blog_url, query), f'href="{public_url}"')
        for url in discovery:
            self.assertNotContains(self.client.get(url), public_url)

        workspace = self.panel.get(self.workspace(article), secure=True)
        self.assertContains(workspace, "Restaurar como borrador")
        self.assertNotContains(workspace, "Ver artículo público")
        self.assertNotContains(workspace, "Guardar borrador")
        self.assertEqual(self.action(article, "restore", second).status_code, 302)
        self.assertEqual(self.action(article, "restore", second).status_code, 409)
        article.refresh_from_db()
        third = article.revisions.get(number=3)
        self.assertEqual(article.state, EditorialArticle.State.DRAFT)
        self.assertEqual(article.published_revision_number, first.number)
        self.assertEqual(third.payload, first.payload)
        self.assertEqual(third.decisions.get(action=EditorialDecision.Action.RESTORED).actor, self.owner)
        headers = {"Authorization": f"Bearer {self.token}"}
        self.assertEqual(self.client.get(api_url, secure=True, headers=headers).status_code, 404)
        self.assertEqual(self.client.patch(
            api_url, {"title": "Agent entry"}, content_type="application/json", secure=True,
            headers={**headers, "If-Match": etag, "Idempotency-Key": "archive-agent-edit"},
        ).status_code, 404)
        self.assertEqual(self.action(article, "publish", third).status_code, 409)
        self.assertEqual(self.action(article, "approve", third).status_code, 302)
        self.assertEqual(self.client.get(public_url).status_code, 404)
        self.assertEqual(self.action(article, "publish", third).status_code, 302)
        republished = Post.objects.get()
        self.assertEqual((republished.pk, republished.slug, republished.created_at), (post.pk, post.slug, post.created_at))
        self.assertIsNone(republished.withdrawn_at)
        self.assertContains(self.client.get(public_url), "Original private body")
        self.assertContains(self.client.get(reverse("sitemap_xml")), public_url)

    def test_archive_and_restore_require_superadmin_and_csrf(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "archive", revision).status_code, 409)
        self.assertEqual(self.action(article, "approve_publish", revision).status_code, 302)
        for operation in ("archive", "restore"):
            data = {"operation": operation, "expected_revision": revision.pk}
            self.assertEqual(self.panel.post(self.workspace(article), data, secure=True).status_code, 403)
            self.client.force_login(self.staff)
            self.assertEqual(self.client.post(self.workspace(article), data, secure=True).status_code, 403)
            self.assertEqual(self.action(article, operation, revision).status_code, 302)

    def test_compare_two_revisions_is_private_read_only_and_escapes_content(self):
        article, _, _ = self.draft()
        first = article.revisions.get()
        self.assertEqual(self.edit(article, first, markdown="<script>alert(7)</script>\nNuevo texto").status_code, 302)
        self.assertEqual(self.edit(article, article.revisions.get(number=2), markdown="Tercera versión").status_code, 302)
        url = reverse("admin:blog_editorialarticle_compare", args=[article.pk])
        self.assertContains(self.panel.get(self.workspace(article), secure=True), url)
        response = self.panel.get(url, {"before": 1, "after": 2}, secure=True)
        self.assertContains(response, "-## Original private body")
        self.assertContains(response, "+&lt;script&gt;alert(7)&lt;/script&gt;")
        self.assertContains(response, "Human-reviewed title")
        self.assertNotContains(response, "<script>alert(7)</script>")
        self.assertNotContains(response, "Tercera versión")
        self.assertTrue({"private", "no-store"} <= set(response["Cache-Control"].split(", ")))
        for selection in ({"before": 1, "after": 1}, {"before": 1, "after": 99}):
            self.assertEqual(self.panel.get(url, selection, secure=True).status_code, 422)
        self.assertEqual(self.client.get(url, secure=True, headers={"Authorization": f"Bearer {self.token}"}).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        self.assertEqual(article.revisions.count(), 3)

    def test_private_media_upload_preview_and_human_takeover(self):
        article, api_url, etag = self.draft()
        first = article.revisions.get()
        add = reverse("admin:blog_mediaasset_add")
        self.panel.get(add, secure=True)
        headers = {"Referer": f"https://testserver{add}", "X-CSRFToken": self.panel.cookies["csrftoken"].value}
        self.assertEqual(self.panel.post(add, {"label": "Private cover"}, secure=True).status_code, 403)
        invalid = self.panel.post(add, {
            "label": "Invalid", "upload": SimpleUploadedFile("bad.png", b"<svg/>", "image/png"),
        }, secure=True, headers=headers)
        self.assertContains(invalid, "Sube una imagen JPEG, PNG o WebP")
        self.assertFalse(MediaAsset.objects.exists())
        original = BytesIO()
        metadata = Image.Exif()
        metadata[274] = 6
        metadata[270] = "SYNTHETIC GPS METADATA"
        Image.new("RGB", (4, 3), "red").save(original, format="JPEG", exif=metadata)
        response = self.panel.post(add, {
            "label": "Private cover", "upload": SimpleUploadedFile("cover.jpg", original.getvalue(), "image/jpeg"),
        }, secure=True, headers=headers)
        self.assertEqual(response.status_code, 302)
        asset = MediaAsset.objects.get()
        image_url = reverse("admin:blog_mediaasset_image", args=[asset.pk])
        image = self.panel.get(image_url, secure=True)
        self.assertEqual(image["Content-Type"], "image/webp")
        self.assertTrue({"private", "no-store"} <= set(image["Cache-Control"].split(", ")))
        self.assertEqual(image["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertNotIn(b"SYNTHETIC GPS METADATA", image.content)
        with Image.open(BytesIO(image.content)) as result:
            self.assertEqual(result.size, (3, 4))
            self.assertFalse(result.getexif())
        agent = {"Authorization": f"Bearer {self.token}"}
        self.assertEqual(self.client.get(image_url, secure=True, headers=agent).status_code, 302)
        self.assertEqual(self.client.patch(api_url, {"hero": {"assetId": str(asset.pk), "alt": "Cover"}},
            secure=True, content_type="application/json",
            headers={**agent, "If-Match": etag, "Idempotency-Key": "private-asset-agent"},
        ).status_code, 422)
        self.assertEqual(self.client.get(api_url, secure=True, headers=agent).status_code, 200)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(image_url, secure=True).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:blog_mediaasset_changelist"), secure=True).status_code, 403)
        self.client.logout()

        blocks = [{"id": "illustration", "type": "image", "assetId": str(asset.pk), "textAlternative": "Diagrama"}]
        self.assertEqual(self.edit(article, first, hero_asset=asset.pk, hero_alt="Portada", blocks=dumps(blocks)).status_code, 302)
        article.refresh_from_db()
        second = article.revisions.get(number=2)
        self.assertIsNone(article.owner_principal_id)
        response = self.panel.get(self.preview(second), secure=True)
        self.assertContains(response, image_url, count=2)
        self.assertContains(response, 'alt="Portada"')
        self.assertContains(response, 'alt="Diagrama"')
        self.assertEqual(self.client.get(api_url, secure=True, headers=agent).status_code, 404)
        self.assertEqual(self.action(article, "approve_publish", second).status_code, 409)
        self.assertEqual(self.client.get("/blog/agent-draft-url/").status_code, 404)
        self.assertEqual(self.edit(article, second).status_code, 302)
        self.assertEqual(self.action(article, "approve_publish", article.revisions.get(number=3)).status_code, 302)
        self.assertNotContains(self.client.get("/blog/agent-draft-url/"), image_url)
        self.assertContains(self.panel.get(self.preview(second), secure=True), image_url, count=2)

    def test_worker_rechecks_scheduler_permissions(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, revision, due).status_code, 302)
        get_user_model().objects.filter(pk=self.owner.pk).update(is_superuser=False)
        self.assertIn("Canceladas 1", self.run_worker(due))
        self.assertEqual(article.publication_jobs.get().status, PublicationJob.Status.CANCELLED)
        self.assertFalse(Post.objects.exists())

    def test_publishing_now_cancels_the_scheduled_job(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, revision, due).status_code, 302)
        self.assertEqual(self.action(article, "publish", revision).status_code, 302)
        self.assertEqual(article.publication_jobs.get().status, PublicationJob.Status.CANCELLED)
        self.assertIn("Publicadas 0", self.run_worker(due))
        self.assertEqual(Post.objects.count(), 1)
        self.assertEqual(revision.decisions.filter(action=EditorialDecision.Action.PUBLISHED).count(), 1)

    def test_worker_stops_after_repeated_transient_errors(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        due = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        self.assertEqual(self.schedule(article, revision, due).status_code, 302)
        job = article.publication_jobs.get()
        with patch("blog.editorial_schedule.publish_approved_revision", side_effect=OperationalError):
            for _ in range(MAX_ATTEMPTS):
                self.run_worker(job.next_attempt_at)
                job.refresh_from_db()
        self.assertEqual((job.status, job.attempts), (PublicationJob.Status.FAILED, MAX_ATTEMPTS))
        self.assertIn("Publicadas 0", self.run_worker(due + timedelta(days=1)))
        self.assertFalse(Post.objects.exists())

    def test_agent_and_staff_cannot_schedule(self):
        article, agent_url, etag = self.draft()
        revision = article.revisions.get()
        headers = {"Authorization": f"Bearer {self.token}"}
        schedule_data = {
            "operation": "schedule", "expected_revision": str(revision.pk), "due_at": "2030-01-15T10:00",
        }
        panel_response = self.client.post(self.workspace(article), schedule_data, secure=True, headers=headers)
        self.assertEqual(panel_response.status_code, 302)
        rest_response = self.client.patch(
            agent_url, {"scheduledAt": "2030-01-15T13:00:00Z"}, content_type="application/json",
            secure=True, headers={**headers, "Idempotency-Key": "schedule-denied-0001", "If-Match": etag},
        )
        self.assertEqual(rest_response.status_code, 422)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(self.workspace(article), schedule_data, secure=True).status_code, 403)
        self.assertFalse(PublicationJob.objects.exists())

    def test_workspace_accepts_same_origin_forms_and_keeps_csrf_checks(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        url = self.workspace(article)
        workspace = self.panel.get(url)
        self.assertEqual(workspace["Referrer-Policy"], "same-origin")
        self.assertEqual(self.panel.get(self.preview(revision))["Referrer-Policy"], "no-referrer")
        data = {"operation": "approve", "expected_revision": revision.pk}
        token = self.panel.cookies["csrftoken"].value
        for origin in ("null", "https://outside.example.test"):
            response = self.panel.post(url, data, headers={"Origin": origin, "X-CSRFToken": token})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.panel.post(url, data, headers={"Origin": "http://testserver"}).status_code, 403)
        response = self.panel.post(url, data, headers={"Origin": "http://testserver", "X-CSRFToken": token})
        self.assertEqual(response.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.state, EditorialArticle.State.APPROVED)

    def test_unified_admin_creates_a_draft_and_can_approve_and_publish_in_one_action(self):
        adding = reverse("admin:blog_editorialarticle_add")
        self.assertContains(self.panel.get(adding, secure=True), "Nuevo borrador")
        response = self.panel.post(adding, {
            "title": "Human article", "slug": "human-article", "language": "es-CL",
            "markdown": "## Draft body", "author": self.author.pk,
        }, secure=True, headers={
            "Referer": f"https://testserver{adding}", "X-CSRFToken": self.panel.cookies["csrftoken"].value,
        })
        self.assertEqual(response.status_code, 302)
        article = EditorialArticle.objects.get()
        self.assertEqual(article.state, EditorialArticle.State.DRAFT)
        self.assertEqual(self.client.get("/blog/human-article/").status_code, 404)
        revision = article.revisions.get()
        for _ in range(2):
            self.assertEqual(self.action(article, "approve_publish", revision).status_code, 302)
        self.assertContains(self.client.get("/blog/human-article/"), "Draft body")
        self.assertEqual(revision.decisions.count(), 2)
        old_url = reverse("admin:blog_post_change", args=[Post.objects.get().pk])
        self.assertRedirects(self.panel.get(old_url, secure=True), self.workspace(article), fetch_redirect_response=False)

    def test_santiago_wall_time_handles_seasonal_offsets_and_dst_transitions(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()

        def schedule_form(value, occurrence=""):
            return ScheduleForm({"expected_revision": revision.pk, "due_at": value, "occurrence": occurrence})

        for local, occurrence, expected in [
            ("2025-01-15T10:00", "", datetime(2025, 1, 15, 13, tzinfo=UTC)),
            ("2025-06-15T10:00", "", datetime(2025, 6, 15, 14, tzinfo=UTC)),
            ("2025-04-05T23:30", "first", datetime(2025, 4, 6, 2, 30, tzinfo=UTC)),
            ("2025-04-05T23:30", "second", datetime(2025, 4, 6, 3, 30, tzinfo=UTC)),
        ]:
            with self.subTest(local=local, occurrence=occurrence), timezone.override("Asia/Tokyo"):
                form = schedule_form(local, occurrence)
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["due_at"], expected)
        self.assertIn("occurrence", schedule_form("2025-04-05T23:30").errors)
        self.assertIn("due_at", schedule_form("2025-09-07T00:30").errors)

    def test_panel_edits_previews_approves_and_publishes_agent_draft(self):
        article, agent_url, _ = self.draft()
        initial = article.revisions.get()
        public_url = "/blog/agent-draft-url/"
        listing = self.panel.get(reverse("admin:blog_editorialarticle_changelist"), {"q": "Private source"}, secure=True)
        self.assertContains(listing, "Private source title")
        self.assertContains(listing, "source-agent")
        self.assertEqual(self.client.get(public_url).status_code, 404)
        self.assertEqual(self.action(article, "publish", initial).status_code, 409)

        self.assertEqual(self.edit(article, initial).status_code, 302)
        revision = article.revisions.get(number=2)
        self.assertEqual(revision.edited_by, self.owner)
        self.assertEqual(initial.payload["title"], "Private source title")
        workspace = self.panel.get(self.workspace(article), secure=True)
        self.assertContains(workspace, "Historial de revisiones")
        self.assertContains(workspace, "Private source title")
        self.assertContains(workspace, "Human-reviewed title")
        preview = self.panel.get(self.preview(revision), secure=True)
        self.assertContains(preview, '<h2 id="article-human-reviewed-body">Human-reviewed body</h2>')
        self.assertIn("private", preview["Cache-Control"])
        self.assertIn("no-store", preview["Cache-Control"])
        self.assertEqual(preview["X-Robots-Tag"], "noindex, nofollow")
        self.assertNotContains(self.panel.get(self.preview(initial), secure=True), "Human-reviewed body")

        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        self.assertEqual(self.client.get(public_url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("sitemap_xml")), public_url)
        self.assertEqual(self.client.get(
            agent_url, secure=True, headers={"Authorization": f"Bearer {self.token}"},
        ).status_code, 404)
        for _ in range(2):
            self.assertEqual(self.action(article, "publish", revision).status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.published_revision_number, 2)
        self.assertEqual(Post.objects.count(), 1)
        self.assertEqual(article.public_post.author, self.author)
        self.assertEqual(article.public_post.category, self.category)
        self.assertEqual(list(article.public_post.tags.all()), [self.tag])
        content = self.client.get(public_url)
        self.assertContains(content, "Human-reviewed title")
        self.assertContains(content, "Reviewed summary")
        self.assertContains(content, "Human-reviewed body")
        self.assertContains(self.client.get(reverse("sitemap_xml")), f"{public_url}</loc>")
        decisions = revision.decisions.all()
        self.assertEqual([decision.action for decision in decisions], ["approved", "published"])
        self.assertEqual([decision.actor for decision in decisions], [self.owner, self.owner])

    def test_preview_requires_superadmin_and_drops_active_markup_and_remote_images(self):
        article, _, _ = self.draft(content={
            "format": "markdown",
            "markdown": "<script>alert('test')</script>\n\n![Secret](https://remote.example.test/private-image.png)",
        })
        revision = article.revisions.get()
        url = self.preview(revision)
        self.assertEqual(self.client.get(url, secure=True).status_code, 302)
        self.assertEqual(self.client.get(
            url, secure=True, headers={"Authorization": f"Bearer {self.token}"},
        ).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        self.assertEqual(self.client.post(self.workspace(article), {
            "operation": "publish", "expected_revision": revision.pk,
        }, secure=True).status_code, 403)
        response = self.panel.get(url, secure=True)
        self.assertContains(response, "Vista previa privada")
        self.assertNotContains(response, "<script>alert")
        self.assertNotContains(response, "remote.example.test/private-image.png")
        self.assertNotContains(response, "googletagmanager.com")
        other = EditorialArticle.objects.create(author=self.author)
        self.assertEqual(self.panel.get(self.preview(revision, article=other.pk), secure=True).status_code, 404)

    def test_edits_invalidate_approval_and_republication_retains_the_public_slug(self):
        article, api_url, etag = self.draft()
        first = article.revisions.get()
        agent_edit = self.client.patch(
            api_url, data={"title": "New agent title"}, content_type="application/json", secure=True,
            headers={
                "Authorization": f"Bearer {self.token}", "If-Match": etag, "Idempotency-Key": "workspace-edit-0001",
            },
        )
        self.assertEqual(agent_edit.status_code, 200)
        second = article.revisions.get(number=2)
        self.assertEqual(self.action(article, "approve", first).status_code, 409)
        self.assertEqual(self.action(article, "approve", second).status_code, 302)
        self.assertEqual(self.edit(article, second).status_code, 302)
        third = article.revisions.get(number=3)
        self.assertEqual(self.action(article, "publish", second).status_code, 409)
        self.assertEqual(self.action(article, "publish", third).status_code, 409)
        self.assertEqual(self.action(article, "approve", third).status_code, 302)
        self.assertEqual(self.action(article, "publish", third).status_code, 302)
        article.refresh_from_db()
        post_id = article.public_post_id

        self.assertEqual(self.edit(article, third, slug="should-not-change", title="Correction").status_code, 302)
        url = "/blog/agent-draft-url/"
        self.assertContains(self.client.get(url), "Human-reviewed title")
        self.assertEqual(self.client.get("/blog/should-not-change/").status_code, 404)
        correction = article.revisions.get(number=4)
        self.assertEqual(self.action(article, "approve", correction).status_code, 302)
        self.assertEqual(self.action(article, "publish", correction).status_code, 302)
        self.assertContains(self.client.get(url), "Correction")
        article.refresh_from_db()
        self.assertEqual(article.public_post_id, post_id)
        self.assertEqual(article.public_post.slug, "agent-draft-url")
        self.assertEqual(article.published_revision_number, correction.number)
        self.assertEqual(second.decisions.get().action, EditorialDecision.Action.APPROVED)
        legacy_change = reverse("admin:blog_post_change", args=[post_id])
        self.assertEqual(self.action_without_csrf(legacy_change).status_code, 403)
        self.assertEqual(self.panel.get(reverse("admin:blog_post_delete", args=[post_id]), secure=True).status_code, 403)

    def action_without_csrf(self, url):
        self.client.force_login(self.owner)
        return self.client.post(url, {"title": "Overwrite public projection"}, secure=True)

    def test_slug_collision_and_failed_publication_leave_the_revision_private(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        self.assertEqual(self.action(article, "approve", revision).status_code, 302)
        collision = Post.objects.create(author=self.author, slug="agent-draft-url", title="Existing public article")
        self.assertEqual(self.action(article, "publish", revision).status_code, 409)
        self.assertContains(self.client.get("/blog/agent-draft-url/"), "Existing public article")
        collision.delete()
        with patch("blog.editorial_workflow._advance", side_effect=WorkflowConflict("interrupted publication")):
            self.assertEqual(self.action(article, "publish", revision).status_code, 409)
        self.assertFalse(Post.objects.exists())
        self.assertFalse(revision.decisions.filter(action=EditorialDecision.Action.PUBLISHED).exists())
        self.assertEqual(self.client.get("/blog/agent-draft-url/").status_code, 404)
        self.assertEqual(self.action(article, "publish", revision).status_code, 302)

    def test_approval_and_publication_are_post_only_and_require_csrf(self):
        article, _, _ = self.draft()
        revision = article.revisions.get()
        url = self.workspace(article)
        self.assertEqual(self.panel.get(f"{url}?operation=approve", secure=True).status_code, 200)
        data = {"operation": "approve", "expected_revision": str(revision.pk)}
        response = self.panel.post(url, data, secure=True, headers={"Referer": f"https://testserver{url}"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(revision.decisions.exists())

    def test_editor_can_move_a_special_block_to_markdown_before_approval(self):
        article, _, _ = self.draft(content={
            "format": "markdown",
            "markdown": "Article with a formula",
            "blocks": [{"id": "formula", "type": "math", "source": "x^2", "textAlternative": "x cuadrado"}],
        })
        initial = article.revisions.get()
        denied = self.action(article, "approve", initial)
        self.assertContains(denied, "Incorpora los bloques especiales", status_code=409)
        self.assertEqual(self.edit(article, initial, markdown="Article with $$x^2$$", blocks="").status_code, 302)
        replacement = article.revisions.get(number=2)
        self.assertNotIn("blocks", replacement.payload["content"])
        self.assertEqual(initial.payload["content"]["blocks"][0]["source"], "x^2")
        self.assertEqual(self.action(article, "approve", replacement).status_code, 302)
