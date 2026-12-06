"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from io import BytesIO

from django import forms
from django.contrib import admin
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.urls import path, reverse
from django.utils.html import format_html

from .models import ContactMessage, Credential

@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "created_at")
    search_fields = ("name", "email", "message")
    list_filter = ("created_at",)


class CredentialAdminForm(forms.ModelForm):
    evidence_upload = forms.FileField(label="Subir o reemplazar respaldo PDF", required=False, help_text="Máximo 5 MB.")
    remove_evidence = forms.BooleanField(label="Retirar respaldo actual", required=False)

    class Meta:
        model = Credential
        fields = "__all__"

    def clean_evidence_upload(self):
        upload = self.cleaned_data["evidence_upload"]
        if upload:
            if upload.size > 5 * 1024 * 1024 or upload.read(5) != b"%PDF-":
                raise forms.ValidationError("Sube un PDF de hasta 5 MB.")
            upload.seek(0)
        return upload

    def clean(self):
        values = super().clean()
        upload = values.get("evidence_upload")
        remove = values.get("remove_evidence")
        if upload and remove:
            self.add_error("remove_evidence", "Elige reemplazar o retirar el respaldo.")
        if values.get("status") == Credential.Status.PUBLISHED and not values.get("verification_url"):
            if not upload and (remove or not self.instance.evidence_pdf):
                self.add_error("status", "Para publicar, añade un enlace público de verificación o un respaldo privado.")
        return values

    def save(self, commit=True):
        upload = self.cleaned_data["evidence_upload"]
        if upload:
            self.instance.evidence_pdf = upload.read()
        elif self.cleaned_data["remove_evidence"]:
            self.instance.evidence_pdf = None
        return super().save(commit=commit)


@admin.register(Credential)
class CredentialAdmin(admin.ModelAdmin):
    form = CredentialAdminForm
    list_display = ("name", "issuer", "category", "status", "issued_on", "expires_on", "featured")
    list_filter = ("status", "issuer", "category", "featured")
    search_fields = ("name", "issuer", "identifier")
    readonly_fields = ("evidence_download",)
    fields = (*list_display, "preview_filename", "verification_url", "verification_kind", "identifier", "evidence_download", "evidence_upload", "remove_evidence")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("evidence_pdf")

    def get_urls(self):
        return [
            path("<path:object_id>/respaldo/", self.admin_site.admin_view(self.download_evidence), name="landing_credential_evidence"),
            *super().get_urls(),
        ]

    @admin.display(description="Respaldo actual")
    def evidence_download(self, obj):
        if obj and obj.pk and obj.evidence_pdf:
            url = reverse(f"{self.admin_site.name}:landing_credential_evidence", args=[obj.pk])
            return format_html('<a href="{}">Descargar respaldo PDF</a>', url)
        return "Sin respaldo"

    def download_evidence(self, request, object_id):
        obj = self.get_object(request, unquote(object_id))
        if obj is None:
            raise Http404
        if not self.has_view_or_change_permission(request, obj):
            raise PermissionDenied
        if not obj.evidence_pdf:
            raise Http404
        return FileResponse(BytesIO(obj.evidence_pdf), as_attachment=True, filename="respaldo.pdf", content_type="application/octet-stream")
