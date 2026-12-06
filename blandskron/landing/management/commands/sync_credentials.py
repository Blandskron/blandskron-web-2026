"""Synchronize public credential records from CREDENTIALS_CATALOG."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from landing.credentials_catalog import CREDENTIALS_CATALOG
from landing.models import Credential


class Command(BaseCommand):
    help = "Sincroniza las credenciales públicas desde CREDENTIALS_CATALOG y valida sus vistas WebP."

    def add_arguments(self, parser):
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Elimina las credenciales existentes antes de cargar el catálogo actual.",
        )
        parser.add_argument(
            "--attach-pdf",
            action="store_true",
            help="Adjunta en evidence_pdf el PDF correspondiente desde static/certificados/ si existe.",
        )

    def handle(self, *args, **options):
        cert_dir = Path(settings.BASE_DIR) / "static" / "certificados"
        vistas_dir = cert_dir / "vistas"
        for spec in CREDENTIALS_CATALOG:
            if not (vistas_dir / spec.preview_filename).is_file():
                raise CommandError(f"Falta la vista previa WebP: {spec.preview_filename}")

        deleted = 0
        created = 0
        updated = 0

        with transaction.atomic():
            if options["replace"]:
                deleted, _ = Credential.objects.all().delete()

            for spec in CREDENTIALS_CATALOG:
                verification_url, verification_kind = spec.verification_target()
                defaults = {
                    "name": spec.name,
                    "issuer": spec.issuer,
                    "category": spec.category,
                    "issued_on": spec.issued_on,
                    "expires_on": spec.expires_on,
                    "verification_url": verification_url,
                    "verification_kind": verification_kind,
                    "status": Credential.Status.PUBLISHED,
                    "featured": spec.featured,
                }
                if options["attach_pdf"]:
                    pdf_path = cert_dir / f"{Path(spec.preview_filename).stem}.pdf"
                    if pdf_path.is_file():
                        defaults["evidence_pdf"] = pdf_path.read_bytes()
                obj, is_created = Credential.objects.update_or_create(
                    preview_filename=spec.preview_filename,
                    defaults=defaults,
                )
                obj.full_clean()
                if is_created:
                    created += 1
                else:
                    updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Credenciales sincronizadas: {created} creadas, {updated} actualizadas, {deleted} eliminadas."
            )
        )
