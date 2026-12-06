"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

import json
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ContactMessage
from .portfolio import PROJECTS


class ContactFlowIntegrationTests(TestCase):
    @patch("landing.views._send_contact_emails")
    def test_contact_request_reaches_view_and_persists_message(self, send_emails):
        response = self.client.post(
            reverse("landing:home"),
            data={
                "name": "Integration User",
                "email": "integration@example.com",
                "message": "Mensaje ficticio de integración.",
                "privacy_accepted": "on",
            },
        )

        self.assertRedirects(response, reverse("landing:home"))
        self.assertEqual(ContactMessage.objects.count(), 1)
        message = ContactMessage.objects.get()
        self.assertEqual(message.name, "Integration User")
        self.assertEqual(message.email, "integration@example.com")
        send_emails.assert_called_once_with(
            name="Integration User",
            email="integration@example.com",
            message_text="Mensaje ficticio de integración.",
        )

    @patch("landing.views._send_contact_emails")
    def test_contact_request_keeps_database_record_when_smtp_fails(self, send_emails):
        def fail_after_checking_persistence(*, name, email, message_text):
            self.assertTrue(ContactMessage.objects.filter(name=name, email=email, message=message_text).exists())
            raise RuntimeError("SMTP unavailable")

        send_emails.side_effect = fail_after_checking_persistence
        response = self.client.post(
            reverse("landing:home"),
            data={
                "name": "Integration User",
                "email": "integration@example.com",
                "message": "El mensaje ficticio debe persistir.",
                "privacy_accepted": "on",
            },
        )

        self.assertRedirects(response, reverse("landing:home"))
        self.assertTrue(ContactMessage.objects.filter(email="integration@example.com").exists())
        send_emails.assert_called_once()


class PublicPagesIntegrationTests(TestCase):
    def test_intro_is_hidden_by_default_and_rendered_before_the_home_header(self):
        response = self.client.get(reverse("landing:home"))
        page = response.content.decode()

        self.assertContains(response, 'class="site-intro" hidden aria-hidden="true"')
        self.assertContains(response, 'id="intro-styles"')
        self.assertLess(page.index('class="site-intro"'), page.index('id="site-header"'))
        self.assertNotContains(self.client.get(reverse("blog:blog_list")), 'class="site-intro"')

    def test_home_links_to_project_details_and_legacy_fragments(self):
        response = self.client.get(reverse("landing:home"))

        self.assertTemplateUsed(response, "landing/partials/_section-separator.html")
        for fragment in ("home", "about", "experience", "services", "projects", "certifications", "education", "contact"):
            self.assertContains(response, f'id="{fragment}"', count=1)

        for slug in PROJECTS:
            self.assertContains(response, reverse("landing:project_detail", args=[slug]))

    def test_home_links_to_all_existing_capabilities_and_each_links_back_to_contact(self):
        home_url = reverse("landing:home")
        home = self.client.get(home_url)
        for slug in ("desarrollo-de-software", "inteligencia-artificial", "automatizacion",
                     "ciberseguridad", "formacion", "investigacion"):
            with self.subTest(slug=slug):
                url = reverse("landing:capability_page", args=[slug])
                self.assertEqual(url, f"/capacidades/{slug}")
                self.assertContains(home, f'href="{url}"')
                self.assertContains(self.client.get(url), f'href="{home_url}#contact"')

    def test_home_references_project_covers_institution_logos_and_footer_animations(self):
        response = self.client.get(reverse("landing:home"))

        assets = [f"img/portfolio/{slug}.webp" for slug in PROJECTS]
        assets += ["img/portfolio/tech-universidad.webp", "img/portfolio/python-chile.webp"]
        assets += [
            f"img/footer/{name}.{extension}"
            for name in ("projects", "experience", "education")
            for extension in ("png", "gif")
        ]
        for asset in assets:
            with self.subTest(asset=asset):
                self.assertIsNotNone(finders.find(asset))
                self.assertContains(response, asset)

    def test_project_pages_have_canonical_and_public_metadata(self):
        sitemap = self.client.get(reverse("sitemap_xml"))

        for slug, project in PROJECTS.items():
            with self.subTest(project=slug):
                url = reverse("landing:project_detail", args=[slug])
                canonical = f"https://www.blandskron.com{url}"
                response = self.client.get(url)
                self.assertContains(response, f'<link rel="canonical" href="{canonical}">', html=True)
                self.assertContains(response, f'<meta property="og:url" content="{canonical}">', html=True)
                self.assertContains(response, project.repository)
                data = json.loads(response.context["structured_data"])
                self.assertEqual(data["@type"], "SoftwareSourceCode")
                self.assertEqual(data["url"], canonical)
                self.assertEqual(data["codeRepository"], project.repository)
                cover = f"https://www.blandskron.com{response.context['project_cover']}"
                self.assertEqual(data["image"], cover)
                self.assertContains(response, f'<meta property="og:image" content="{cover}">', html=True)
                self.assertContains(response, f'<meta name="twitter:image" content="{cover}">', html=True)
                self.assertContains(sitemap, f"<loc>{canonical}</loc>")

        self.assertEqual(self.client.get(reverse("landing:project_detail", args=["desconocido"])).status_code, 404)

    def test_project_details_include_their_illustration_and_expanded_content(self):
        for slug, project in PROJECTS.items():
            with self.subTest(project=slug):
                response = self.client.get(reverse("landing:project_detail", args=[slug]))
                self.assertContains(response, f"img/portfolio/{slug}.webp")
                self.assertContains(response, project.image_alt)
                self.assertGreaterEqual(len(project.detail_points), 2)
                for point in project.detail_points:
                    self.assertContains(response, point)

    def test_public_pages_resolve_through_root_urlconf(self):
        routes = (
            ("landing:home", "landing/index.html"),
            ("landing:credential_list", "landing/credentials.html"),
            ("blog:blog_list", "blog/list.html"),
            ("landing:privacy_policy", "landing/legal/privacy.html"),
            ("landing:terms_and_conditions", "landing/legal/terms.html"),
            ("landing:cookies_policy", "landing/legal/cookies.html"),
            ("landing:accessibility", "landing/legal/accessibility.html"),
        )

        for route_name, template_name in routes:
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template_name)
                self.assertContains(response, '<main id="main-content" tabindex="-1">', count=1)
                self.assertContains(response, 'href="#main-content"', count=1)

    def test_machine_readable_public_files_are_reachable(self):
        robots = self.client.get(reverse("robots_txt"))
        llm = self.client.get(reverse("llm_txt"))

        self.assertEqual(robots.status_code, 200)
        self.assertEqual(robots["Content-Type"], "text/plain; charset=utf-8")
        self.assertIn("Disallow: /blandskron-panel/", robots.content.decode())
        self.assertEqual(llm.status_code, 200)
        self.assertIn("# Blandskron", llm.content.decode())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_browser_policy_preserves_http_preview_and_requires_https_upgrades_over_tls(self):
        path = reverse("landing:offline")
        preview = self.client.get(path)
        policy = preview["Content-Security-Policy"]
        self.assertIn("object-src 'none'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("/dist/fonts/", policy)
        self.assertNotIn("'unsafe-inline'", policy)
        self.assertNotIn("upgrade-insecure-requests", policy)
        self.assertIn("upgrade-insecure-requests", self.client.get(path, secure=True)["Content-Security-Policy"])
        self.assertContains(preview, "data-reload-page")
        self.assertContains(preview, '<meta name="robots" content="noindex, follow" />', html=True)

    def test_error_and_operational_pages_use_the_errors_namespace(self):
        cases = (
            ("/ruta-inexistente/", 404, "errors/404.html"),
            (reverse("landing:maintenance"), 503, "errors/503.html"),
            (reverse("landing:offline"), 200, "errors/offline.html"),
        )

        for path, status_code, template_name in cases:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, status_code)
                self.assertTemplateUsed(response, template_name)

    def test_not_found_recovery_links_navigate_in_the_current_tab(self):
        response = self.client.get("/ruta-inexistente/")
        for url, label in (
            ("/", "Ir al inicio"),
            (reverse("landing:terms_and_conditions"), "Conocer Blandskron"),
            ("/#contact", "Contactar al equipo"),
        ):
            with self.subTest(url=url):
                self.assertContains(
                    response,
                    f'<a class="btn-outline" href="{url}">{label}</a>',
                    status_code=404,
                    html=True,
                )
