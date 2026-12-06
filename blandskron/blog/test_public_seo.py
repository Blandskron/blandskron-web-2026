import json
import re
from datetime import UTC, datetime
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from blandskron.seo import SITE_URL

from .models import AuthorProfile, EditorialArticle, Post


class PublicSeoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="public-writer")
        cls.post = Post.objects.create(
            title="A & B </script><script>unsafe()</script>", slug="existing-url",
            content="## Public Markdown\n\nA published body.", author=cls.author,
        )
        cls.updated = datetime(2026, 11, 15, 16, 30, tzinfo=UTC)
        Post.objects.filter(pk=cls.post.pk).update(updated_at=cls.updated)
        cls.article = EditorialArticle.objects.create(author=cls.author, public_post=cls.post)
        cls.article.revisions.create(number=1, payload={"title": "Private planned correction"})
        for number in range(8):
            Post.objects.create(title=f"Entry {number}", content="Example", author=cls.author)

    def test_blog_list_has_canonical_pagination_and_noindex_for_filters(self):
        listing = reverse("blog:blog_list")
        for params, path, directive in [
            ({"page": 1}, listing, "index, follow"),
            ({"page": 2, "utm_source": "example"}, f"{listing}?page=2", "index, follow"),
            ({"q": "A & B"}, f"{listing}?q=A+%26+B", "noindex, follow"),
            ({"category": "arbitrary", "tag": "missing"}, f"{listing}?category=arbitrary&tag=missing", "noindex, follow"),
        ]:
            with self.subTest(params=params):
                response = self.client.get(listing, params)
                link = f'<link rel="canonical" href="{SITE_URL}{path.replace("&", "&amp;")}">'
                self.assertContains(response, link, count=1)
                self.assertContains(response, f'<meta name="robots" content="{directive}" />', count=1)
        self.assertContains(response, 'type="application/rss+xml"')
        self.assertContains(response, 'type="application/atom+xml"')

    def test_article_publishes_structured_metadata_without_breaking_the_script(self):
        path = reverse("blog:post_detail", args=[self.post.slug])
        response = self.client.get(path, {"utm_campaign": "example"})
        self.assertContains(response, f'<link rel="canonical" href="{SITE_URL}{path}">', count=1)
        self.assertContains(response, '<meta property="og:type" content="article" />')
        self.assertNotContains(response, "<script>unsafe()</script>")
        script = re.search(r'<script type="application/ld\+json">(.*?)</script>', response.content.decode()).group(1)
        article, breadcrumbs = json.loads(script)["@graph"]
        self.assertEqual(article["headline"], self.post.title)
        self.assertEqual(article["dateModified"], self.updated.isoformat())
        self.assertEqual(article["author"], {"@type": "Organization", "name": "Blandskron"})
        self.assertNotContains(response, self.author.username)
        self.assertEqual(breadcrumbs["itemListElement"][-1]["item"], f"{SITE_URL}{path}")
        self.assertNotContains(response, "Private planned correction")

    def test_feeds_and_sitemap_include_only_public_data_and_stable_ids(self):
        path = reverse("blog:post_detail", args=[self.post.slug])
        url = f"{SITE_URL}{path}"
        rss = self.client.get(reverse("blog:rss_feed"))
        atom = self.client.get(reverse("blog:atom_feed"))
        sitemap = self.client.get(reverse("sitemap_xml"))
        self.assertTrue(rss["Content-Type"].startswith("application/rss+xml"))
        self.assertTrue(atom["Content-Type"].startswith("application/atom+xml"))
        ns = {"a": "http://www.w3.org/2005/Atom", "s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        entries = ElementTree.fromstring(rss.content).findall("./channel/item")
        entry = next(item for item in entries if item.findtext("guid") == url)
        self.assertEqual(entry.findtext("title"), self.post.title)
        self.assertEqual(entry.findtext("description"), "Public Markdown A published body.")
        entries = ElementTree.fromstring(atom.content).findall("a:entry", ns)
        entry = next(item for item in entries if item.findtext("a:id", namespaces=ns) == url)
        self.assertEqual(entry.findtext("a:title", namespaces=ns), self.post.title)
        entries = ElementTree.fromstring(sitemap.content).findall("s:url", ns)
        entry = next(item for item in entries if item.findtext("s:loc", namespaces=ns) == url)
        self.assertEqual(entry.findtext("s:lastmod", namespaces=ns), self.updated.isoformat())
        for response in (rss, atom, sitemap):
            self.assertNotContains(response, "Private planned correction")
            self.assertNotContains(response, "/blandskron-panel/")
            self.assertNotContains(response, "/api/editorial/")
            self.assertNotContains(response, self.author.username)

        Post.objects.filter(pk=self.post.pk).update(title="Corrected\x0b title", summary="<em>A & B</em>")
        entries = ElementTree.fromstring(self.client.get(reverse("blog:rss_feed")).content).findall("./channel/item")
        entry = next(item for item in entries if item.findtext("guid") == url)
        self.assertEqual(entry.findtext("title"), "Corrected title")
        self.assertEqual(entry.findtext("description"), "&lt;em&gt;A &amp; B&lt;/em&gt;")

    def test_author_profile_is_opt_in_across_articles_feeds_and_sitemap(self):
        profile = AuthorProfile.objects.create(user=self.author, display_name="Firma editorial", slug="firma-editorial", bio="Biografía autorizada.")
        article_url = reverse("blog:post_detail", args=[self.post.slug])
        profile_url = reverse("blog:author_detail", args=[profile.slug])
        sitemap_url = reverse("sitemap_xml")
        self.assertEqual(self.client.get(profile_url).status_code, 404)
        self.assertNotContains(self.client.get(article_url), profile.display_name)
        self.assertNotContains(self.client.get(sitemap_url), profile_url)
        profile.is_public = True
        profile.save(update_fields=["is_public"])
        listing = self.client.get(profile_url)
        self.assertContains(listing, profile.bio)
        self.assertContains(listing, f'<link rel="canonical" href="{SITE_URL}{profile_url}">')
        self.assertContains(self.client.get(article_url), f'href="{profile_url}"')
        for route in (article_url, profile_url, reverse("blog:rss_feed"), reverse("blog:atom_feed")):
            response = self.client.get(route)
            self.assertContains(response, profile.display_name)
            self.assertNotContains(response, self.author.username)
        self.assertContains(self.client.get(sitemap_url), profile_url)
        Post.objects.filter(author=self.author).update(withdrawn_at=self.updated)
        self.assertEqual(self.client.get(profile_url).status_code, 404)
        self.assertNotContains(self.client.get(sitemap_url), profile_url)
