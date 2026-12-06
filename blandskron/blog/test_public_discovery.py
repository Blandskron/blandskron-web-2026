from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from blandskron.seo import SITE_URL

from .models import Category, Post, Tag


class PageLinks(HTMLParser):
    def __init__(self, response):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.heading_ids = []
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "a" and "href" in attributes:
            self.links.append(attributes)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and "id" in attributes:
            self.heading_ids.append(attributes["id"])


class PublicBlogDiscoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="public-test-author")
        cls.category = Category.objects.create(name="Pruebas de rendimiento", slug="rendimiento")
        cls.other_category = Category.objects.create(name="Pruebas de interfaces", slug="interfaces")
        cls.tag = Tag.objects.create(name="Mediciones")
        cls.other_tag = Tag.objects.create(name="Interacción")
        cls.unused_tag = Tag.objects.create(name="Sin publicar")
        cls.unused_category = Category.objects.create(name="Sin actividad pública", slug="sin-publicaciones")

    def post(self, title, *, category=None, tag=None, **fields):
        record = Post.objects.create(title=title, author=self.author, category=category, **fields)
        if tag is not None:
            record.tags.add(tag)
        return record

    def test_search_filters_and_count_only_include_matching_public_articles(self):
        wanted = self.post("Artículo seleccionado", category=self.category, tag=self.tag, summary="Medir picos")
        self.post("Otra categoría", category=self.other_category, tag=self.tag, content="Medir picos")
        self.post("Otra etiqueta", category=self.category, tag=self.other_tag, content="Medir picos")
        self.post("Título distinto", category=self.category, tag=self.tag, content="Otro tema")
        response = self.client.get(reverse("blog:blog_list"), {
            "q": "  Medir picos  ", "category": self.category.slug, "tag": self.tag.slug,
        })
        self.assertContains(response, wanted.title)
        for title in ("Otra categoría", "Otra etiqueta", "Título distinto", self.unused_tag.name, self.unused_category.name):
            self.assertNotContains(response, title)
        self.assertContains(response, 'name="q" value="Medir picos"')
        self.assertContains(response, f'value="{self.category.slug}" selected')
        links = PageLinks(response).links
        switch = next(link for link in links if parse_qs(urlsplit(link["href"]).query).get("tag") == [self.other_tag.slug])
        self.assertEqual(parse_qs(urlsplit(switch["href"]).query), {
            "q": ["Medir picos"], "category": [self.category.slug], "tag": [self.other_tag.slug],
        })
        self.assertContains(
            self.client.get(reverse("blog:blog_list"), {"category": "missing"}),
            "No se encontraron artículos.",
        )

    def test_pagination_keeps_all_filters_and_stable_order_on_equal_dates(self):
        records = [
            self.post(f"Informe de cola {number}", category=self.category, tag=self.tag)
            for number in range(10)
        ]
        Post.objects.filter(pk__in=[record.pk for record in records]).update(created_at=records[0].created_at)
        params = {"q": "Informe de cola", "category": self.category.slug, "tag": self.tag.slug}
        first = self.client.get(reverse("blog:blog_list"), params)
        self.assertEqual([post.pk for post in first.context["page"]], [record.pk for record in reversed(records[2:])])
        next_url = next(link["href"] for link in PageLinks(first).links if link.get("rel") == "next")
        self.assertEqual(parse_qs(urlsplit(next_url).query), {**{k: [v] for k, v in params.items()}, "page": ["2"]})
        second = self.client.get(reverse("blog:blog_list") + next_url)
        self.assertEqual([post.pk for post in second.context["page"]], [records[1].pk, records[0].pk])
        self.assertContains(second, "Página 2 de 2")
        self.assertEqual(self.client.get(reverse("blog:blog_list"), {**params, "page": "invalid"}).context["page"].number, 1)

    def test_article_toc_has_nested_unique_anchors_and_retains_internal_links(self):
        article = self.post("Artículo con índice", slug="old-article-url", category=self.category, tag=self.tag, content=(
            "## Datos & código\n\n### Paso inicial\n\n## Datos & código\n\n"
            "[Salto interno](#datos-codigo) · [Ruta interna](/blog/) · [Blandskron](https://blandskron.com/blog/) · "
            "[Alias](https://www.blandskron.com/blog/) · [Esta instancia](http://testserver/blog/) · "
            "[Otra web](https://blandskron.com.example.test/) · [Referencia](//docs.example.test/) · "
            "[Correo de ejemplo](mailto:editor@example.test)"
        ))
        url = reverse("blog:post_detail", args=[article.slug])
        self.assertEqual(url, "/blog/old-article-url/")
        response = self.client.get(url)
        self.assertContains(response, "En este artículo")
        self.assertContains(response, "Datos &amp; código")
        toc = response.context["article_toc"]
        self.assertEqual(toc[0]["children"][0]["name"], "Paso inicial")
        parsed = PageLinks(response)
        article_ids = [value for value in parsed.heading_ids if value.startswith("article-")]
        self.assertEqual(len(set(article_ids)), 3)
        anchors = [link["href"] for link in parsed.links if link["href"].startswith("#article-")]
        self.assertEqual(set(anchors), {f"#{value}" for value in article_ids})
        self.assertGreater(anchors.count(f'#{toc[0]["anchor"]}'), 1)
        internal = [
            "/blog/", "https://blandskron.com/blog/", "https://www.blandskron.com/blog/",
            "http://testserver/blog/", "mailto:editor@example.test", *anchors,
        ]
        for link in parsed.links:
            if link["href"] in internal:
                self.assertNotIn("target", link)
            elif link["href"] in ("https://blandskron.com.example.test/", "//docs.example.test/"):
                self.assertEqual(link["target"], "_blank")
                self.assertEqual(set(link["rel"].split()), {"noopener", "noreferrer"})
        self.assertContains(self.client.get(reverse("sitemap_xml")), f"{url}</loc>")

    def test_no_index_is_rendered_for_a_post_without_headings(self):
        article = self.post("Sin encabezados", content="Un párrafo simple.")
        self.assertNotContains(self.client.get(reverse("blog:post_detail", args=[article.slug])), "En este artículo")

    def test_related_articles_prioritize_shared_tags_and_skip_withdrawn_or_unrelated_posts(self):
        article = self.post("Principal", category=self.category, tag=self.tag)
        by_category = self.post("Misma categoría", category=self.category)
        by_tag = self.post("Misma etiqueta", category=self.other_category, tag=self.tag)
        by_both_tags = self.post("Dos etiquetas", category=self.other_category, tag=self.tag)
        article.tags.add(self.other_tag)
        by_both_tags.tags.add(self.other_tag)
        self.post("Archivado", category=self.category, tag=self.tag, withdrawn_at=timezone.now())
        self.post("Sin coincidencias", category=self.other_category)
        response = self.client.get(reverse("blog:post_detail", args=[article.slug]))
        self.assertEqual(list(response.context["related_articles"]), [by_both_tags, by_tag, by_category])
        self.assertContains(response, "Artículos relacionados")
        self.assertNotContains(response, "Archivado")
        self.assertNotContains(response, "Sin coincidencias")

    def test_topic_archives_require_three_public_posts_and_keep_filter_urls(self):
        category_url = reverse("blog:topic_detail", args=["categoria", self.category.slug])
        tag_url = reverse("blog:topic_detail", args=["etiqueta", self.tag.slug])
        blog_url = reverse("blog:blog_list")
        self.assertEqual(self.client.get(category_url).status_code, 404)
        self.post("Archivado", category=self.category, tag=self.tag, withdrawn_at=timezone.now())
        articles = [self.post(f"Contenido {number}", category=self.category, tag=self.tag) for number in range(2)]
        self.assertEqual(self.client.get(tag_url).status_code, 404)
        self.assertEqual(self.client.get(blog_url, {"tag": self.tag.slug}).status_code, 200)
        for number in range(2, 9):
            self.post(f"Contenido {number}", category=self.category, tag=self.tag)
        for topic_url in (category_url, tag_url):
            self.assertContains(self.client.get(blog_url), topic_url)
            self.assertContains(self.client.get(reverse("sitemap_xml")), topic_url)
            second = self.client.get(topic_url, {"page": 2, "utm_source": "fixture"})
            self.assertContains(second, f'<link rel="canonical" href="{SITE_URL}{topic_url}?page=2">')
            self.assertEqual(list(second.context["page"]), [articles[0]])
            self.assertNotContains(second, "Archivado")

    def test_blog_landmarks_and_link_names_with_bounded_preview_queries(self):
        created = self.post("Título del artículo", content="Inicio " + ("x" * 3000) + " final")
        for number in range(7):
            self.post(f"Artículo {number}", summary="Resumen editorial")
        with self.assertNumQueries(5):
            listing = self.client.get(reverse("blog:blog_list"))
        self.assertContains(listing, '<main id="main-content" tabindex="-1">', count=1)
        self.assertContains(listing, f'aria-labelledby="post-link-{created.pk} post-title-{created.pk}"')
        item = next(post for post in listing.context["page"] if post.pk == created.pk)
        self.assertIn("content", item.get_deferred_fields())
        self.assertTrue(item.preview_text.startswith("Inicio "))
        self.assertLess(len(item.preview_text), 3000)
        detail = self.client.get(reverse("blog:post_detail", args=[created.slug]))
        self.assertContains(detail, '<main id="main-content" tabindex="-1">', count=1)
        self.assertContains(detail, " final")

    def test_article_has_focusable_overflow_and_defers_later_images(self):
        post = self.post("Código e imágenes", content=(
            "## Ejemplo\n\n![Portada](/static/img/logo.png)\n\n"
            "    Un bloque de código\n\n"
            "| Uno | Dos |\n| --- | --- |\n| tres | cuatro |\n\n"
            "![Diagrama](/static/img/logo.png)"
        ))
        detail = self.client.get(reverse("blog:post_detail", args=[post.slug]))
        self.assertContains(detail, '<h2 id="article-ejemplo" tabindex="-1">Ejemplo</h2>')
        self.assertContains(detail, '<pre tabindex="0">')
        self.assertContains(detail, '<table tabindex="0" role="table">')
        self.assertContains(detail, '<img src="/static/img/logo.png" alt="Portada" decoding="async">', html=True)
        self.assertContains(detail, '<img src="/static/img/logo.png" alt="Diagrama" decoding="async" loading="lazy">', html=True)

    def test_navigation_policy_across_landing_project_blog_and_legal_pages(self):
        article = self.post("Navegación pública", content="Contenido")
        routes = [
            reverse("landing:home"),
            reverse("landing:project_detail", args=["agnara"]),
            reverse("landing:privacy_policy"),
            reverse("landing:maintenance"),
            reverse("blog:blog_list"),
            reverse("blog:post_detail", args=[article.slug]),
        ]
        external = 0
        for route in routes:
            response = self.client.get(route)
            links = PageLinks(response).links
            self.assertTrue(links, route)
            for link in links:
                location = urlsplit(link["href"])
                if not location.hostname or location.hostname in {"blandskron.com", "www.blandskron.com", "testserver"}:
                    self.assertNotIn("target", link, (route, location.path))
                elif location.scheme in ("", "http", "https"):
                    external += 1
                    self.assertEqual(link.get("target"), "_blank", (route, location.hostname))
                    self.assertIn("noopener", link.get("rel", "").split())
        self.assertGreater(external, 0)
