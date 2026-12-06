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
from django.utils.formats import date_format
from django.utils.html import format_html

from .agent_access import (
    MAX_CREDENTIAL_HOURS,
    AgentAccessDenied,
    editorial_service_enabled,
    issue_staging_credential,
)
from .editorial_admin import EditorialArticleAdmin
from .editorial_permissions import can_manage_editorial, can_view_articles, visible_articles
from .media_admin import MediaAssetAdmin
from .models import AuthorProfile, Category, EditorialAgent, EditorialAgentCredential, EditorialArticle, MediaAsset, Post, Tag


admin.site.register(EditorialArticle, EditorialArticleAdmin)
admin.site.register(MediaAsset, MediaAssetAdmin)


@admin.register(AuthorProfile)
class AuthorProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "is_public")
    list_filter = ("is_public",)
    search_fields = ("display_name", "slug")
    prepopulated_fields = {"slug": ("display_name",)}

    def has_view_permission(self, request, obj=None):
        return can_manage_editorial(request.user)

    has_module_permission = has_add_permission = has_change_permission = has_delete_permission = has_view_permission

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
        return can_view_articles(request.user)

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
        article = visible_articles(request.user, EditorialArticle.objects.filter(public_post=post)).first() if post else None
        if article is None:
            raise Http404
        return HttpResponseRedirect(reverse("admin:blog_editorialarticle_change", args=[article.pk]))


class EditorialSuperuserAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return can_manage_editorial(request.user)

    def has_view_permission(self, request, obj=None):
        return can_manage_editorial(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    def issue_credential_view(self, request, *, agent=None):
        if not self.has_view_permission(request):
            raise PermissionDenied
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        form = IssueCredentialForm(request.POST if request.method == "POST" else None, agent=agent)
        context = {
            **self.admin_site.each_context(request),
            "title": "Emitir clave API editorial",
            "opts": self.model._meta,
            "agent": agent,
            "form": form,
            "audience_configured": bool(settings.EDITORIAL_AGENT_AUDIENCE),
            "service_enabled": editorial_service_enabled(),
        }
        if request.method == "POST" and form.is_valid():
            agent = agent or form.cleaned_data["agent"]
            try:
                with transaction.atomic():
                    credential, token = issue_staging_credential(
                        agent, form.cleaned_data["ttl_hours"], allow_disabled=True,
                    )
                    self.log_addition(request, credential, f"Emitió la clave editorial {credential.pk}.")
            except AgentAccessDenied as denied:
                message = (
                    "Configura EDITORIAL_AGENT_AUDIENCE para emitir claves."
                    if denied.status == 401 else "El agente o el autor responsable está inactivo."
                )
                form.add_error(None, message)
            else:
                context.update(agent=agent, credential=credential, token=token)
        response = TemplateResponse(request, "admin/blog/editorialagent/issue_key.html", context)
        response["Cache-Control"] = "private, no-store"
        return response


class IssueCredentialForm(forms.Form):
    agent = forms.ModelChoiceField(
        label="Agente editorial",
        queryset=EditorialAgent.objects.filter(is_active=True, author__is_active=True).order_by("label"),
    )
    NO_EXPIRY = "never"
    ttl_hours = forms.TypedChoiceField(
        label="Vigencia",
        choices=(
            ("1", "1 hora"),
            ("24", "24 horas"),
            ("168", "7 días"),
            ("360", "15 días"),
            (str(MAX_CREDENTIAL_HOURS), "30 días"),
            (NO_EXPIRY, "Sin caducidad"),
        ),
        coerce=lambda value: None if value == IssueCredentialForm.NO_EXPIRY else int(value),
        initial="24",
        help_text="Una clave sin caducidad sirve hasta que la revoques. Úsala solo con agentes de confianza.",
    )

    def __init__(self, *args, agent=None, **kwargs):
        super().__init__(*args, **kwargs)
        if agent is not None:
            del self.fields["agent"]


@admin.register(EditorialAgent)
class EditorialAgentAdmin(EditorialSuperuserAdmin):
    fields = ("label", "author", "is_active", "issue_key_link")
    list_display = ("label", "author", "is_active", "issue_key_link")
    list_select_related = ("author",)

    def has_add_permission(self, request):
        return can_manage_editorial(request.user)

    def has_change_permission(self, request, obj=None):
        return can_manage_editorial(request.user)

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
        if not self.has_view_permission(request):
            raise PermissionDenied
        agent = self.get_object(request, str(object_id))
        if agent is None:
            raise Http404
        return self.issue_credential_view(request, agent=agent)


@admin.register(EditorialAgentCredential)
class EditorialAgentCredentialAdmin(EditorialSuperuserAdmin):
    list_display = ("id", "agent", "audience", "issued_at", "expiry", "revoked_at", "is_current")
    list_select_related = ("agent__author",)
    fields = ("id", "agent", "audience", "issued_at", "expiry", "revoked_at")
    readonly_fields = fields
    actions = ("revoke_selected",)

    def has_add_permission(self, request):
        return can_manage_editorial(request.user)

    def has_change_permission(self, request, obj=None):
        return False

    def add_view(self, request, form_url="", extra_context=None):
        return self.issue_credential_view(request)

    @admin.display(description="Vence", ordering="expires_at")
    def expiry(self, credential):
        if credential.expires_at is None:
            return "Sin caducidad"
        return date_format(timezone.localtime(credential.expires_at), "DATETIME_FORMAT")

    @admin.display(boolean=True, description="Utilizable")
    def is_current(self, credential):
        return (
            editorial_service_enabled()
            and credential.audience == settings.EDITORIAL_AGENT_AUDIENCE
            and credential.revoked_at is None
            and (credential.expires_at is None or credential.expires_at > timezone.now())
            and credential.agent.is_active
            and credential.agent.author.is_active
        )

    @admin.action(permissions=["view"], description="Revocar las claves API seleccionadas")
    def revoke_selected(self, request, queryset):
        if not self.has_view_permission(request):
            raise PermissionDenied
        with transaction.atomic():
            eligible = queryset.filter(revoked_at__isnull=True)
            credentials = list(eligible.select_for_update())
            revoked = eligible.update(revoked_at=timezone.now())
            for credential in credentials:
                self.log_change(request, credential, "Revocó la clave editorial.")
        self.message_user(request, f"Claves revocadas: {revoked}.", messages.SUCCESS)
