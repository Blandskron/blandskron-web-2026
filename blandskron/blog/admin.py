"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponseNotAllowed, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from .agent_access import (
    MAX_CREDENTIAL_HOURS,
    AgentAccessDenied,
    issue_staging_credential,
    revoke_staging_credentials,
)
from .editorial_admin import EditorialArticleAdmin
from .models import Category, EditorialAgent, EditorialAgentCredential, EditorialArticle, Post, Tag


admin.site.register(EditorialArticle, EditorialArticleAdmin)

@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Post)
class LegacyPostAdmin(admin.ModelAdmin):
    # Preserve bookmarks to the old admin while routing edits through revisions.
    def has_module_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_staff and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        if not self.has_view_permission(request) or request.method not in ("GET", "HEAD"):
            raise PermissionDenied
        return HttpResponseRedirect(reverse("admin:blog_editorialarticle_changelist"))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        if not self.has_view_permission(request) or request.method not in ("GET", "HEAD"):
            raise PermissionDenied
        post = self.get_object(request, object_id)
        article = EditorialArticle.objects.filter(public_post=post, legacy=False).first() if post else None
        if article is None:
            raise Http404
        return HttpResponseRedirect(reverse("admin:blog_editorialarticle_change", args=[article.pk]))


class StagingSuperuserAdmin(admin.ModelAdmin):
    def _can_manage(self, request):
        return (
            (settings.EDITORIAL_AGENT_STAGING_ENABLED or settings.EDITORIAL_AGENT_PRODUCTION_ENABLED)
            and bool(settings.EDITORIAL_AGENT_AUDIENCE)
            and request.user.is_active
            and request.user.is_superuser
        )

    def has_module_permission(self, request):
        return self._can_manage(request)

    def has_view_permission(self, request, obj=None):
        return self._can_manage(request)

    def has_delete_permission(self, request, obj=None):
        return False


class IssueCredentialForm(forms.Form):
    ttl_hours = forms.IntegerField(
        label="Vigencia en horas", min_value=1, max_value=MAX_CREDENTIAL_HOURS, initial=24,
    )


@admin.register(EditorialAgent)
class EditorialAgentAdmin(StagingSuperuserAdmin):
    fields = ("label", "author", "is_active", "issue_key_link")
    list_display = ("label", "author", "is_active", "issue_key_link")
    list_select_related = ("author",)

    def has_add_permission(self, request):
        return self._can_manage(request)

    def has_change_permission(self, request, obj=None):
        return self._can_manage(request)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "author":
            kwargs["queryset"] = db_field.remote_field.model.objects.filter(is_active=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        if obj is None:
            return ("issue_key_link",)
        return ("label", "author", "issue_key_link")

    @admin.display(description="Clave API")
    def issue_key_link(self, agent):
        if agent is None or agent._state.adding or not agent.is_active or not agent.author.is_active:
            return "—"
        url = reverse("admin:blog_editorialagent_issue_key", args=[agent.pk])
        return format_html('<a href="{}">Emitir clave API</a>', url)

    def get_urls(self):
        return [
            path(
                "<uuid:object_id>/emitir-clave/",
                self.admin_site.admin_view(self.issue_key),
                name="blog_editorialagent_issue_key",
            ),
            *super().get_urls(),
        ]

    def issue_key(self, request, object_id):
        if not self._can_manage(request):
            raise PermissionDenied
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        agent = self.get_object(request, str(object_id))
        if agent is None:
            raise Http404
        form = IssueCredentialForm(request.POST if request.method == "POST" else None)
        context = {
            **self.admin_site.each_context(request),
            "title": "Emitir clave API editorial",
            "opts": self.model._meta,
            "agent": agent,
            "form": form,
        }
        if request.method == "POST" and form.is_valid():
            try:
                with transaction.atomic():
                    credential, token = issue_staging_credential(agent, form.cleaned_data["ttl_hours"])
                    self.log_change(request, agent, f"Emitió la clave editorial {credential.pk}.")
            except AgentAccessDenied:
                form.add_error(None, "El agente o el autor responsable está inactivo.")
            else:
                context.update(credential=credential, token=token)
        response = TemplateResponse(request, "admin/blog/editorialagent/issue_key.html", context)
        response["Cache-Control"] = "private, no-store"
        return response


@admin.register(EditorialAgentCredential)
class EditorialAgentCredentialAdmin(StagingSuperuserAdmin):
    list_display = ("id", "agent", "issued_at", "expires_at", "revoked_at", "is_current")
    list_select_related = ("agent__author",)
    fields = ("id", "agent", "audience", "issued_at", "expires_at", "revoked_at")
    readonly_fields = fields
    actions = ("revoke_selected",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).filter(audience=settings.EDITORIAL_AGENT_AUDIENCE)

    @admin.display(boolean=True, description="Activa")
    def is_current(self, credential):
        return (
            credential.revoked_at is None
            and credential.expires_at > timezone.now()
            and credential.agent.is_active
            and credential.agent.author.is_active
        )

    @admin.action(permissions=["view"], description="Revocar las claves API seleccionadas")
    def revoke_selected(self, request, queryset):
        if not self._can_manage(request):
            raise PermissionDenied
        with transaction.atomic():
            eligible = queryset.filter(revoked_at__isnull=True)
            credentials = list(eligible.select_for_update())
            revoked = revoke_staging_credentials(eligible)
            for credential in credentials:
                self.log_change(request, credential, "Revocó la clave editorial.")
        self.message_user(request, f"Claves revocadas: {revoked}.", messages.SUCCESS)
