from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from .agent_access import AgentAccessDenied, authorize_agent, issue_staging_credential
from .drafts import InvalidDraft, create_draft, get_draft, update_draft
from .models import ArticleRevision, DraftMutation, EditorialAgent, EditorialArticle, Post, Tag


@override_settings(
    EDITORIAL_AGENT_STAGING_ENABLED=True,
    EDITORIAL_AGENT_AUDIENCE="https://staging.example.test/api/editorial/v1",
)
class PersistedDraftTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="draft-author")
        cls.agent = EditorialAgent.objects.create(label="draft-agent", author=cls.author)
        cls.other_agent = EditorialAgent.objects.create(label="other-agent", author=cls.author)
        cls.credential, token = issue_staging_credential(cls.agent, 24)
        _, other_token = issue_staging_credential(cls.other_agent, 24)
        cls.bearer = f"Bearer {token}"
        cls.other_bearer = f"Bearer {other_token}"
        cls.tag = Tag.objects.create(name="Engineering")
        cls.published = Post.objects.create(
            author=cls.author, slug="existing-article", title="Public article", content="Published body",
        )
        cls.published.tags.add(cls.tag)

    def create(self, **fields):
        return create_draft(
            self.bearer,
            {
                "schemaVersion": "1",
                "title": "Private draft",
                "content": {"format": "markdown", "markdown": "Confidential working text"},
                **fields,
            },
            idempotency_key="create-draft-0001",
        )

    def edit(self, revision, changes, *, key="update-draft-0001", bearer=None):
        return update_draft(
            self.bearer if bearer is None else bearer,
            revision.article_id,
            changes,
            expected_revision=revision.pk,
            idempotency_key=key,
        )

    def test_writes_persist_snapshots_with_stable_article_identity(self):
        initial = self.create(summary="Temporary summary", tagIds=[str(self.tag.pk)])
        latest = self.edit(initial, {"summary": None, "title": "  Revised title  ", "tagIds": []})

        self.assertNotEqual(initial.pk, latest.pk)
        self.assertEqual(initial.article_id, latest.article_id)
        self.assertEqual(latest.schema_version, "1")
        self.assertEqual(latest.number, 2)
        self.assertEqual(latest.created_by_id, self.agent.pk)
        self.assertEqual(get_draft(self.bearer, str(initial.article_id)).pk, latest.pk)
        initial.refresh_from_db()
        self.assertEqual(initial.payload["summary"], "Temporary summary")
        self.assertEqual(initial.payload["tagIds"], [str(self.tag.pk)])
        self.assertEqual(initial.article.author_id, self.author.pk)
        self.assertEqual(initial.article.owner_principal_id, self.agent.pk)
        self.assertNotIn("summary", latest.payload)
        self.assertEqual(latest.payload["title"], "Revised title")
        self.assertEqual(latest.payload["language"], "es-CL")
        self.assertEqual(latest.payload["tagIds"], [])
        self.assertEqual(latest.payload["content"], initial.payload["content"])

        initial.payload["title"] = "Attempt to rewrite history"
        with self.assertRaises(ValidationError):
            initial.save()

    def test_private_drafts_never_change_the_public_blog_list_search_detail_or_sitemap(self):
        initial = self.create(slug=self.published.slug, tagIds=[str(self.tag.pk)])
        self.edit(initial, {"slug": "private-only-slug", "title": "Latest private draft"})

        url = reverse("blog:post_detail", args=[self.published.slug])
        self.assertEqual(url, "/blog/existing-article/")
        detail = self.client.get(url)
        self.assertContains(detail, self.published.title)
        self.assertContains(detail, self.published.content)
        self.assertNotContains(detail, "Confidential working text")
        self.assertEqual(self.client.get("/blog/private-only-slug/").status_code, 404)
        self.assertEqual(self.client.get(f"/blog/{initial.article_id}/").status_code, 404)
        listing = self.client.get(reverse("blog:blog_list"))
        self.assertContains(listing, url)
        self.assertNotContains(listing, "Latest private draft")
        search = self.client.get(reverse("blog:blog_list"), {"q": "Confidential working text"})
        self.assertNotContains(search, "Private draft")
        self.assertNotContains(search, "Latest private draft")
        tagged = self.client.get(reverse("blog:blog_list"), {"tag": self.tag.slug})
        self.assertContains(tagged, self.published.title)
        self.assertNotContains(tagged, "Latest private draft")
        sitemap = self.client.get(reverse("sitemap_xml"))
        self.assertContains(sitemap, f"{url}</loc>")
        self.assertNotContains(sitemap, "private-only-slug")
        self.assertNotContains(sitemap, str(initial.article_id))
        self.assertEqual(Post.objects.count(), 1)

    def test_other_principals_revoked_credentials_and_published_states_cannot_write(self):
        initial = self.create()
        for action in (
            lambda: get_draft(self.other_bearer, initial.article_id),
            lambda: self.edit(initial, {"title": "Intrusion"}, bearer=self.other_bearer),
            lambda: get_draft(self.other_bearer, uuid4()),
        ):
            with self.assertRaises(AgentAccessDenied) as denied:
                action()
            self.assertEqual((denied.exception.status, denied.exception.code), (404, "draft_not_found"))
        with self.assertRaises(AgentAccessDenied) as denied:
            authorize_agent(self.bearer, "publish_article")
        self.assertEqual(denied.exception.status, 403)

        EditorialArticle.objects.filter(pk=initial.article_id).update(
            public_post=self.published, published_revision_number=1,
        )
        with self.assertRaises(AgentAccessDenied) as denied:
            self.edit(initial, {"title": "Unauthorized published edit"})
        self.assertEqual(denied.exception.status, 409)

        self.credential.revoked_at = self.credential.issued_at
        self.credential.save(update_fields=["revoked_at"])
        with self.assertRaises(AgentAccessDenied) as denied:
            self.create()
        self.assertEqual(denied.exception.status, 401)
        self.assertEqual(initial.article.revisions.count(), 1)
        self.assertEqual(Post.objects.count(), 1)

    def test_retries_preserve_the_original_result_and_stale_changes_do_not_write(self):
        initial = self.create()
        latest = self.edit(initial, {"summary": "First change"})
        self.assertEqual(self.create().pk, initial.pk)
        self.assertEqual(self.edit(initial, {"summary": "First change"}).pk, latest.pk)
        with self.assertRaises(AgentAccessDenied) as conflict:
            self.edit(initial, {"summary": "Other change"})
        self.assertEqual((conflict.exception.status, conflict.exception.code), (409, "idempotency_conflict"))
        with self.assertRaises(AgentAccessDenied) as conflict:
            self.edit(initial, {"summary": "Other change"}, key="different-key-0001")
        self.assertEqual((conflict.exception.status, conflict.exception.code), (412, "revision_conflict"))
        noop = self.edit(latest, {"summary": "First change"}, key="same-content-0001")
        self.assertEqual(noop.pk, latest.pk)
        self.assertEqual(initial.article.revisions.count(), 2)

        EditorialArticle.objects.filter(pk=initial.article_id).update(owner_principal=None)
        for retry in (self.create, lambda: self.edit(initial, {"summary": "First change"})):
            with self.assertRaises(AgentAccessDenied) as denied:
                retry()
            self.assertEqual(denied.exception.status, 404)

    def test_validation_and_failed_transactions_leave_no_partial_revisions(self):
        for fields in (
            {"state": "published"},
            {"publishedAt": "2026-12-04T12:00:00Z"},
            {"authorId": "other-author"},
            {"ownerPrincipalId": str(self.other_agent.pk)},
            {"seo": {"noindex": True}},
            {"title": "   "},
            {"tagIds": ["9999999999999999999"]},
            {"content": {
                "format": "markdown", "markdown": "",
                "blocks": [{"id": "cite", "type": "citation", "referenceId": "absent"}],
            }},
        ):
            with self.subTest(fields=fields), self.assertRaises(InvalidDraft):
                self.create(**fields)
        self.assertFalse(EditorialArticle.objects.exists())
        self.assertFalse(DraftMutation.objects.exists())
        initial = self.create()
        with patch("blog.drafts._record_result", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.edit(initial, {"title": "Interrupted edit"})
        self.assertEqual(get_draft(self.bearer, initial.article_id).pk, initial.pk)
        self.assertEqual(ArticleRevision.objects.count(), 1)
        self.assertEqual(self.edit(initial, {"title": "Interrupted edit"}).number, 2)


class LegacyPostSnapshotTests(TransactionTestCase):
    migrate_from = [("blog", "0003_editorialagent_editorialagentcredential")]
    migrate_to = [("blog", "0009_seed_categories")]

    def restore_database_schema(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_backfill_and_reapply_preserve_post_ids_content_tags_and_urls(self):
        self.addCleanup(self.restore_database_schema)
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old = executor.loader.project_state(self.migrate_from).apps
        author = old.get_model("auth", "User").objects.create(username="legacy-author")
        tag = old.get_model("blog", "Tag").objects.create(name="Python", slug="python")
        old_post = old.get_model("blog", "Post")
        published = old_post.objects.create(
            author_id=author.pk, title="Historical title", slug="historical-url", content="Original Markdown",
        )
        published.tags.add(tag)
        unroutable = old_post.objects.create(author_id=author.pk, title="Invalid slug", slug="invalid/path")

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        current = executor.loader.project_state(self.migrate_to).apps.get_model("blog", "Post").objects.get(pk=published.pk)
        snapshot = EditorialArticle.objects.get(public_post_id=current.pk)
        revision = snapshot.revisions.get(number=1)
        self.assertEqual(current.slug, published.slug)
        self.assertEqual(current.content, published.content)
        self.assertEqual(current.created_at, published.created_at)
        self.assertEqual(current.category.slug, "ingenieria-de-software")
        self.assertTrue(snapshot.legacy)
        self.assertIsNone(snapshot.owner_principal_id)
        self.assertEqual(snapshot.published_revision_number, 1)
        self.assertEqual(revision.payload["tagIds"], [str(tag.pk)])
        self.assertEqual(revision.payload["content"]["markdown"], published.content)
        self.assertEqual(revision.created_at, published.updated_at)
        self.assertIsNone(EditorialArticle.objects.get(public_post_id=unroutable.pk).published_revision_number)
        url = "/blog/historical-url/"
        MigrationExecutor(connection).migrate([("blog", "0004_editorial_storage")])
        MigrationExecutor(connection).migrate(self.migrate_to)
        self.assertEqual(EditorialArticle.objects.get(public_post_id=current.pk).pk, snapshot.pk)
        self.assertEqual(ArticleRevision.objects.count(), 2)

        self.restore_database_schema()
        snapshot.refresh_from_db()
        self.assertFalse(snapshot.legacy)
        self.assertTrue(snapshot.revisions.filter(pk=revision.pk).exists())
        self.assertEqual(snapshot.revisions.get(number=snapshot.published_revision_number).payload["categoryId"],
                         str(current.category_id))
        self.assertEqual(snapshot.public_post_id, published.pk)
        self.assertIsNone(snapshot.public_post.withdrawn_at)
        self.assertContains(self.client.get(url), "Original Markdown")
        self.assertContains(self.client.get(reverse("sitemap_xml")), f"{url}</loc>")
        self.assertEqual(ArticleRevision.objects.count(), 3)
