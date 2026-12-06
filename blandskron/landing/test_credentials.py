from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .credentials_catalog import CREDENTIALS_CATALOG, LINKEDIN_PROFILE_URL, PLATZI_PROFILE_URL
from .models import Credential


class CredentialCatalogTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.url = reverse("landing:credential_list")

    def create_credential(self, name, **changes):
        values = {
            "name": name, "issuer": "Emisor de prueba", "category": Credential.Category.CERTIFICATION,
            "issued_on": self.today - timedelta(days=7), "status": Credential.Status.PUBLISHED,
            "verification_url": "https://example.com/verificacion",
        }
        values.update(changes)
        return Credential.objects.create(**values)

    def test_only_published_issued_credentials_appear_and_private_fields_stay_private(self):
        self.create_credential("Visible", featured=True, identifier="IDENTIFICADOR_PRIVADO", evidence_pdf=b"%PDF-PRIVADO")
        self.create_credential("Borrador privado", status=Credential.Status.DRAFT, featured=True)
        self.create_credential("Archivada privada", status=Credential.Status.ARCHIVED, featured=True)
        self.create_credential("Emisión futura", issued_on=self.today + timedelta(days=1), featured=True)
        for route in (self.url, reverse("landing:home")):
            response = self.client.get(route)
            self.assertContains(response, "Visible")
            for marker in ("IDENTIFICADOR_PRIVADO", "%PDF-PRIVADO", "Borrador privado", "Archivada privada", "Emisión futura"):
                self.assertNotContains(response, marker)
            self.assertContains(response, 'target="_blank" rel="noopener noreferrer"')
        self.assertContains(self.client.get(self.url, {"q": "IDENTIFICADOR_PRIVADO"}), "No se encontraron credenciales")

    def test_filters_include_the_expiry_day_and_travel_with_pagination(self):
        for index in range(10):
            self.create_credential(f"Certificación {index}", expires_on=self.today)
        self.create_credential("Certificación vencida", expires_on=self.today - timedelta(days=1))
        self.create_credential("Certificación sin fecha")
        self.create_credential("Otro tipo", category=Credential.Category.COMMUNITY, expires_on=self.today)

        filters = {"q": "Emisor", "categoria": "certificacion", "vigencia": "vigente"}
        first = self.client.get(self.url, filters)
        self.assertEqual(len(first.context["page"]), 8)
        self.assertContains(first, "q=Emisor&amp;categoria=certificacion&amp;vigencia=vigente&amp;page=2")
        final = self.client.get(self.url, {**filters, "page": 2})
        self.assertEqual(len(final.context["page"]), 2)
        self.assertNotContains(final, "Certificación vencida")
        self.assertContains(self.client.get(self.url, {"vigencia": "vencida"}), "Certificación vencida")
        self.assertContains(self.client.get(self.url, {"vigencia": "sin-vencimiento"}), "Certificación sin fecha")


class CredentialAdminTests(TestCase):
    def test_superadmin_can_publish_with_pdf_and_only_authorized_staff_can_download_it(self):
        users = get_user_model()
        superuser = users.objects.create_superuser(username="credential-admin")
        self.client.force_login(superuser)
        add = reverse("admin:landing_credential_add")
        data = {
            "name": "Respaldo sintético", "issuer": "Emisor de prueba", "category": "certificacion",
            "issued_on": "2025-01-01", "status": "published", "identifier": "Solo panel", "_save": "Guardar",
        }
        missing = self.client.post(add, data)
        self.assertContains(missing, "Para publicar, añade un enlace público de verificación o un respaldo privado.")
        invalid = self.client.post(add, {**data, "evidence_upload": SimpleUploadedFile("invalido.pdf", b"texto")})
        self.assertContains(invalid, "Sube un PDF de hasta 5 MB.")
        pdf = b"%PDF-1.4\nRespaldo sintetico\n%%EOF"
        created = self.client.post(add, {**data, "evidence_upload": SimpleUploadedFile("evidencia.pdf", pdf)})
        self.assertRedirects(created, reverse("admin:landing_credential_changelist"))

        credential = Credential.objects.get()
        edit = reverse("admin:landing_credential_change", args=[credential.pk])
        self.assertContains(self.client.get(edit), "Descargar respaldo PDF")
        invalid_edit = self.client.post(edit, {**data, "remove_evidence": "on"})
        self.assertContains(invalid_edit, "Para publicar, añade un enlace público de verificación o un respaldo privado.")
        self.assertEqual(bytes(Credential.objects.get().evidence_pdf), pdf)
        self.assertNotContains(self.client.get(reverse("landing:credential_list")), "Solo panel")

        download = reverse("admin:landing_credential_evidence", args=[credential.pk])
        self.client.logout()
        self.assertEqual(self.client.get(download).status_code, 302)
        staff = users.objects.create_user(username="credential-reviewer", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(download).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(content_type__app_label="landing", codename="view_credential"))
        response = self.client.get(download)
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), pdf)


class CredentialPreviewAndSyncTests(TestCase):
    def test_preview_images_and_verification_labels_render_and_filter_by_issuer(self):
        today = timezone.localdate()
        Credential.objects.create(
            name="Certificado CertiProf de prueba",
            issuer="CertiProf",
            category=Credential.Category.CERTIFICATION,
            issued_on=today - timedelta(days=5),
            preview_filename="certiprof-artificial-intelligence.webp",
            verification_url=LINKEDIN_PROFILE_URL,
            verification_kind=Credential.Verification.LINKEDIN,
            status=Credential.Status.PUBLISHED,
            featured=True,
        )
        Credential.objects.create(
            name="Ruta Platzi de prueba",
            issuer="Platzi",
            category=Credential.Category.FORMATION,
            issued_on=today - timedelta(days=3),
            preview_filename="platzi-ai-academy.webp",
            verification_url=PLATZI_PROFILE_URL,
            verification_kind=Credential.Verification.ISSUER_PROFILE,
            status=Credential.Status.PUBLISHED,
        )

        catalog = self.client.get(reverse("landing:credential_list"))
        self.assertContains(catalog, "certificados/vistas/certiprof-artificial-intelligence.webp")
        self.assertContains(catalog, "certificados/vistas/platzi-ai-academy.webp")
        self.assertContains(catalog, "Consultar perfil en LinkedIn")
        self.assertContains(catalog, "Ver perfil en la plataforma")
        self.assertContains(catalog, "emisor=CertiProf")
        self.assertContains(catalog, "emisor=Platzi")

        filtered = self.client.get(reverse("landing:credential_list"), {"emisor": "Platzi"})
        self.assertContains(filtered, "Ruta Platzi de prueba")
        self.assertNotContains(filtered, "Certificado CertiProf de prueba")
        self.assertContains(filtered, 'class="hero-badge hero-badge--outline credential-reset"')
        self.assertContains(filtered, 'class="credential-footer-actions"')
        self.assertTemplateUsed(filtered, "landing/partials/_section-separator.html")

        home = self.client.get(reverse("landing:home"))
        self.assertContains(home, "certificados/vistas/certiprof-artificial-intelligence.webp")
        self.assertContains(home, "Consultar perfil en LinkedIn")
        self.assertTemplateUsed(home, "landing/partials/_section-separator.html")

    def test_sync_credentials_command_loads_catalog_and_replaces_existing_rows(self):
        Credential.objects.create(
            name="Registro previo",
            issuer="Alura Latam",
            category=Credential.Category.FORMATION,
            issued_on=timezone.localdate() - timedelta(days=10),
            verification_url="https://example.com/old",
            status=Credential.Status.PUBLISHED,
        )

        out = StringIO()
        call_command("sync_credentials", replace=True, stdout=out)
        self.assertIn(f"{len(CREDENTIALS_CATALOG)} creadas", out.getvalue())
        self.assertIn("1 eliminadas", out.getvalue())
        self.assertEqual(Credential.objects.count(), len(CREDENTIALS_CATALOG))
        self.assertFalse(Credential.objects.filter(name="Registro previo").exists())

        for cred in Credential.objects.all():
            self.assertIsNotNone(finders.find(f"certificados/vistas/{cred.preview_filename}"))
            if cred.issuer == "Platzi":
                self.assertEqual(cred.verification_url, PLATZI_PROFILE_URL)
                self.assertEqual(cred.verification_kind, Credential.Verification.ISSUER_PROFILE)
            elif cred.issuer == "CertiProf":
                self.assertEqual(cred.verification_url, LINKEDIN_PROFILE_URL)
                self.assertEqual(cred.verification_kind, Credential.Verification.LINKEDIN)
            elif cred.issuer == "Coursera":
                self.assertTrue(cred.verification_url.startswith("https://coursera.org/verify/"))
                self.assertEqual(cred.verification_kind, Credential.Verification.CERTIFICATE)

        out_again = StringIO()
        call_command("sync_credentials", stdout=out_again)
        self.assertIn(f"0 creadas, {len(CREDENTIALS_CATALOG)} actualizadas, 0 eliminadas", out_again.getvalue())

    def test_sync_without_replace_keeps_existing_evidence_when_pdf_is_missing(self):
        spec = CREDENTIALS_CATALOG[0]
        Credential.objects.create(
            name=spec.name,
            issuer=spec.issuer,
            category=spec.category,
            issued_on=spec.issued_on,
            preview_filename=spec.preview_filename,
            status=Credential.Status.PUBLISHED,
            evidence_pdf=b"%PDF-respaldo-previo",
        )

        call_command("sync_credentials", attach_pdf=True, stdout=StringIO())

        self.assertEqual(Credential.objects.count(), len(CREDENTIALS_CATALOG))
        kept = Credential.objects.get(preview_filename=spec.preview_filename)
        self.assertEqual(bytes(kept.evidence_pdf), b"%PDF-respaldo-previo")
