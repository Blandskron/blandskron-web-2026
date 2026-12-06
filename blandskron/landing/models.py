"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from django.core.validators import RegexValidator, URLValidator
from django.db import models
from django.db.models import F, Q

class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>"


class CredentialQuerySet(models.QuerySet):
    def public(self, today):
        return self.filter(status=self.model.Status.PUBLISHED, issued_on__lte=today).defer("identifier", "evidence_pdf")


class Credential(models.Model):
    class Category(models.TextChoices):
        FORMATION = "formacion", "Formación"
        CERTIFICATION = "certificacion", "Certificación"
        ACCREDITATION = "acreditacion", "Acreditación"
        COMMUNITY = "comunidad", "Comunidad"

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        PUBLISHED = "published", "Publicada"
        ARCHIVED = "archived", "Archivada"

    class Verification(models.TextChoices):
        CERTIFICATE = "certificate", "Verificar credencial"
        ISSUER_PROFILE = "issuer_profile", "Ver perfil en la plataforma"
        LINKEDIN = "linkedin", "Consultar perfil en LinkedIn"

    name = models.CharField("nombre", max_length=160)
    category = models.CharField("categoría", max_length=20, choices=Category.choices)
    issuer = models.CharField("emisor", max_length=160)
    issued_on = models.DateField("emisión")
    expires_on = models.DateField("vencimiento", blank=True, null=True)
    identifier = models.CharField("identificador privado", max_length=100, blank=True)
    verification_url = models.URLField(
        "enlace público de verificación", blank=True, validators=[URLValidator(schemes=["https"])],
        help_text="Usa una URL HTTPS autorizada para compartir, sin identificadores privados ni enlaces de acceso temporal.",
    )
    verification_kind = models.CharField("tipo de enlace", max_length=16, choices=Verification.choices, default=Verification.CERTIFICATE, blank=True)
    preview_filename = models.CharField(
        "imagen del certificado", max_length=180, blank=True,
        validators=[RegexValidator(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\.webp\Z", "Usa el nombre del WebP de certificados/vistas/.")],
        help_text="Nombre del archivo WebP en static/certificados/vistas/, sin la ruta.",
    )
    status = models.CharField("estado", max_length=12, choices=Status.choices, default=Status.DRAFT)
    featured = models.BooleanField("destacar en portada", default=False)
    evidence_pdf = models.BinaryField("respaldo privado", null=True, blank=True)

    objects = CredentialQuerySet.as_manager()

    class Meta:
        verbose_name = "credencial profesional"
        verbose_name_plural = "credenciales profesionales"
        ordering = ("-issued_on", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(expires_on__isnull=True) | Q(expires_on__gte=F("issued_on")),
                name="credential_valid_dates",
                violation_error_message="El vencimiento debe ser igual o posterior a la emisión.",
            ),
            models.CheckConstraint(
                condition=~Q(status="published") | ~Q(verification_url="") | Q(evidence_pdf__isnull=False),
                name="credential_public_requires_evidence",
            ),
        ]

    def __str__(self):
        return self.name
