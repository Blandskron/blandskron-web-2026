"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from django.contrib.auth.models import User
from django.forms import modelform_factory
from django.test import TestCase
from django.urls import reverse

from .models import Post, Tag


class BlogFlowIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username="integration-author")
        cls.security = Tag.objects.create(name="Seguridad")
        cls.devops = Tag.objects.create(name="DevOps")

        cls.security_post = Post.objects.create(
            title="Seguridad ficticia para equipos",
            author=cls.author,
            content="Contenido ficticio sobre controles de seguridad.",
        )
        cls.security_post.tags.add(cls.security)

        cls.devops_post = Post.objects.create(
            title="Pipelines ficticios con DevOps",
            author=cls.author,
            content="Contenido ficticio sobre automatización y pipelines.",
        )
        cls.devops_post.tags.add(cls.devops)

    def test_blog_list_reads_posts_from_database_and_renders_template(self):
        response = self.client.get(reverse("blog:blog_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blog/list.html")
        self.assertContains(response, self.security_post.title)
        self.assertContains(response, self.devops_post.title)

    def test_blog_search_and_tag_filters_cross_view_and_orm(self):
        search_response = self.client.get(
            reverse("blog:blog_list"),
            {"q": "pipelines"},
        )
        tag_response = self.client.get(
            reverse("blog:blog_list"),
            {"tag": self.security.slug},
        )

        self.assertContains(search_response, self.devops_post.title)
        self.assertNotContains(search_response, self.security_post.title)
        self.assertContains(tag_response, self.security_post.title)
        self.assertNotContains(tag_response, self.devops_post.title)
        self.assertContains(tag_response, f'<a href="?tag={self.security.slug}"')
        self.assertContains(tag_response, f'<a href="{reverse("blog:blog_list")}"')

    def test_post_detail_resolves_slug_and_renders_content(self):
        response = self.client.get(
            reverse(
                "blog:post_detail",
                kwargs={"slug": self.security_post.slug},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blog/detail.html")
        self.assertContains(response, self.security_post.title)
        self.assertContains(response, self.security_post.content)

    def test_article_assets_load_only_in_post_details(self):
        detail = self.client.get(reverse("blog:post_detail", args=[self.security_post.slug]))
        assets = ("css/blog-code.css", "js/blog.js")
        for asset in assets:
            with self.subTest(asset=asset):
                self.assertContains(detail, asset, count=1)
        self.assertNotContains(detail, "katex.min.css")

        for route in ("landing:home", "blog:blog_list", "landing:privacy_policy"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                for asset in assets:
                    self.assertNotContains(response, asset)

    def test_admin_style_form_generates_routable_slugs_for_non_ascii_titles(self):
        post_form = modelform_factory(Post, fields=["title", "slug", "author", "content"])

        for title in ("…", "日本語", "…"):
            with self.subTest(title=title):
                form = post_form(data={
                    "title": title,
                    "slug": "",
                    "author": self.author.pk,
                    "content": "Contenido ficticio.",
                })
                self.assertTrue(form.is_valid(), form.errors)
                post = form.save()
                url = reverse("blog:post_detail", args=[post.slug])

                self.assertContains(self.client.get(url), title)
                self.assertContains(self.client.get(reverse("blog:blog_list")), url)
                self.assertContains(self.client.get(reverse("sitemap_xml")), f"{url}</loc>")

    def test_blog_and_sitemap_skip_unroutable_records_imported_directly(self):
        Post.objects.bulk_create([
            Post(title="Registro sin slug", slug="", author=self.author),
            Post(title="Registro con slug inválido", slug="mal/slug", author=self.author),
        ])

        blog = self.client.get(reverse("blog:blog_list"))
        self.assertNotContains(blog, "Registro sin slug")
        self.assertNotContains(blog, "Registro con slug inválido")
        self.assertContains(blog, self.security_post.title)

        sitemap = self.client.get(reverse("sitemap_xml"))
        valid_url = reverse("blog:post_detail", args=[self.security_post.slug])
        self.assertContains(sitemap, f"{valid_url}</loc>")
        self.assertNotContains(sitemap, "mal/slug")

    def test_unknown_post_is_handled_by_django_404(self):
        response = self.client.get(
            reverse("blog:post_detail", kwargs={"slug": "missing-integration-post"})
        )

        self.assertEqual(response.status_code, 404)
