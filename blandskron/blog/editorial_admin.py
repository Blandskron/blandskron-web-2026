from datetime import datetime

from django import forms
from django.contrib.auth import get_user_model
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import OuterRef, Subquery
from django.db.models.fields.json import KeyTextTransform
from django.http import Http404, HttpResponseNotAllowed, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse

from .agent_access import AgentAccessDenied
from .drafts import InvalidDraft
from .editorial_context import ARTICLE_OUTLINE, EDITORIAL_GUIDE
from .editorial_schedule import SANTIAGO, cancel_publication, santiago_instants, schedule_publication
from .editorial_workflow import (
    WorkflowConflict,
    approve_and_publish,
    approve_revision,
    can_manage_editorial,
    create_human_draft,
    publish_revision,
    save_working_draft,
    working_revision,
)
from .models import ArticleRevision, Category, EditorialArticle, PublicationJob, Tag
from .templatetags.blog_filters import render_markdown


class RevisionForm(forms.Form):
    expected_revision = forms.UUIDField(widget=forms.HiddenInput)


class ScheduleForm(RevisionForm):
    due_at = forms.CharField(
        label="Fecha y hora de Santiago (Chile)", max_length=16,
        widget=forms.TextInput(attrs={"type": "datetime-local", "step": 60}),
    )
    occurrence = forms.ChoiceField(
        label="Si la hora se repite por el cambio de horario", required=False,
        choices=[("", "Sin selección"), ("first", "Primera ocurrencia"), ("second", "Segunda ocurrencia")],
    )

    def clean(self):
        data = super().clean()
        if "due_at" not in data:
            return data
        value = data["due_at"]
        try:
            wall_time = datetime.strptime(value, "%Y-%m-%dT%H:%M")
        except ValueError:
            self.add_error("due_at", "Ingresa una fecha y hora válidas.")
            return data
        instants = santiago_instants(wall_time)
        if not instants:
            self.add_error("due_at", "Esta hora no existe en Santiago por el cambio de horario.")
        elif len(instants) == 2 and not data.get("occurrence"):
            self.add_error("occurrence", "Elige la primera o segunda ocurrencia de esta hora.")
        else:
            data["due_at"] = instants[-1] if data.get("occurrence") == "second" else instants[0]
        return data


class CancelScheduleForm(RevisionForm):
    job_id = forms.UUIDField(widget=forms.HiddenInput)


class EditDraftForm(RevisionForm):
    title = forms.CharField(label="Título", max_length=200)
    summary = forms.CharField(label="Resumen", max_length=320, required=False)
    slug = forms.SlugField(label="Slug", max_length=50, required=False)
    language = forms.CharField(label="Idioma", max_length=64)
    markdown = forms.CharField(label="Markdown", max_length=100000, required=False, strip=False, widget=forms.Textarea)
    category = forms.ModelChoiceField(label="Categoría", queryset=Category.objects.all(), required=False)
    tags = forms.ModelMultipleChoiceField(label="Etiquetas", queryset=Tag.objects.order_by("name"), required=False)
    blocks = forms.JSONField(
        label="Bloques especiales (JSON)", required=False, widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Para publicarlos en el blog actual, incorpora su contenido al Markdown y vacía este campo.",
    )

    def __init__(self, revision, *args, **kwargs):
        self.payload = revision.payload if revision else {
            "title": "", "language": "es-CL", "tagIds": [], "content": {"format": "markdown", "markdown": ""},
        }
        content = self.payload["content"]
        super().__init__(*args, initial={
            "expected_revision": revision.pk if revision else None,
            "title": self.payload["title"],
            "summary": self.payload.get("summary", ""),
            "slug": self.payload.get("slug", ""),
            "language": self.payload["language"],
            "markdown": content["markdown"],
            "category": self.payload.get("categoryId"),
            "tags": self.payload["tagIds"],
            "blocks": content.get("blocks"),
        }, **kwargs)
        self.fields["slug"].disabled = revision is not None and revision.article.published_revision_number is not None

    def changes(self):
        data = self.cleaned_data
        content = {**self.payload["content"], "markdown": data["markdown"]}
        if data["blocks"] is None:
            content.pop("blocks", None)
        else:
            content["blocks"] = data["blocks"]
        tags = [str(tag.pk) for tag in data["tags"]]
        changes = {
            "title": data["title"],
            "summary": data["summary"] or None,
            "language": data["language"],
            "content": content,
            "categoryId": str(data["category"].pk) if data["category"] else None,
            "tagIds": self.payload["tagIds"] if set(tags) == set(self.payload["tagIds"]) else tags,
        }
        if not self.fields["slug"].disabled:
            changes["slug"] = data["slug"] or None
        return changes


class NewDraftForm(EditDraftForm):
    expected_revision = None
    author = forms.ModelChoiceField(label="Autor responsable", queryset=get_user_model().objects.filter(is_active=True))


def _private(response, *, referrer_policy="same-origin"):
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    # A same-origin form POST uses its document's policy to serialize Origin.
    response["Referrer-Policy"] = referrer_policy
    return response


class EditorialArticleAdmin(admin.ModelAdmin):
    list_display = ("revision_title", "author", "owner_principal", "state", "updated_at")
    list_filter = ("state",)
    search_fields = ("working_title", "author__username", "owner_principal__label")
    list_select_related = ("author", "owner_principal")
    ordering = ("-updated_at",)

    def has_module_permission(self, request):
        return can_manage_editorial(request.user)

    def has_view_permission(self, request, obj=None):
        return can_manage_editorial(request.user)

    def has_change_permission(self, request, obj=None):
        return can_manage_editorial(request.user)

    def has_add_permission(self, request):
        return can_manage_editorial(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        current_title = ArticleRevision.objects.filter(
            article_id=OuterRef("pk"), number=OuterRef("working_revision_number"),
        ).annotate(title_text=KeyTextTransform("title", "payload")).values("title_text")
        return super().get_queryset(request).filter(legacy=False).annotate(working_title=Subquery(current_title))

    @admin.display(description="Título", ordering="working_title")
    def revision_title(self, article):
        return article.working_title

    def get_urls(self):
        return [
            path(
                "<uuid:object_id>/vista-previa/<uuid:revision_id>/",
                self.admin_site.admin_view(self.preview),
                name="blog_editorialarticle_preview",
            ),
            *super().get_urls(),
        ]

    def _article(self, request, object_id):
        if not self.has_view_permission(request):
            raise PermissionDenied
        article = self.get_object(request, str(object_id))
        if article is None:
            raise Http404
        return article

    def add_view(self, request, form_url="", extra_context=None):
        if not self.has_add_permission(request):
            raise PermissionDenied
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        form = NewDraftForm(None, request.POST if request.method == "POST" else None)
        form.fields["author"].initial = request.user.pk
        status = 200
        if request.method == "POST":
            status = 422
            if form.is_valid():
                try:
                    article = create_human_draft(request.user, form.cleaned_data["author"], form.changes())
                except InvalidDraft:
                    form.add_error(None, "Revisa el contenido y los metadatos del borrador.")
                except AgentAccessDenied:
                    form.add_error(None, "No se pudo guardar en este momento. Inténtalo de nuevo.")
                    status = 503
                else:
                    self.message_user(request, "Borrador creado.", messages.SUCCESS)
                    return _private(HttpResponseRedirect(reverse("admin:blog_editorialarticle_change", args=[article.pk])))
        return _private(TemplateResponse(request, "admin/blog/editorialarticle/new_draft.html", {
            **self.admin_site.each_context(request),
            **(extra_context or {}),
            "title": "Nuevo borrador",
            "opts": self.model._meta,
            "form": form,
            "editorial_guide": EDITORIAL_GUIDE,
            "article_outline": ARTICLE_OUTLINE,
        }, status=status))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        article = self._article(request, object_id)
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        revision = working_revision(article)
        form = EditDraftForm(revision)
        jobs = article.publication_jobs.select_related("revision")
        pending = jobs.filter(status=PublicationJob.Status.PENDING).first()
        latest_job = pending or jobs.order_by("-created_at", "-pk").first()
        schedule_initial = {"expected_revision": revision.pk}
        if pending:
            local_due = pending.due_at.astimezone(SANTIAGO)
            schedule_initial["due_at"] = local_due.strftime("%Y-%m-%dT%H:%M")
            if len(santiago_instants(local_due.replace(tzinfo=None))) == 2:
                schedule_initial["occurrence"] = "second" if local_due.fold else "first"
        schedule_form = ScheduleForm(initial=schedule_initial)
        error = None
        status = 200
        if request.method == "POST":
            action = request.POST.get("operation")
            if action == "save":
                form = EditDraftForm(revision, request.POST)
                submitted = form
            elif action == "schedule":
                schedule_form = ScheduleForm(request.POST)
                submitted = schedule_form
            elif action == "cancel_schedule":
                submitted = CancelScheduleForm(request.POST)
            else:
                submitted = RevisionForm(request.POST)
            if not submitted.is_valid():
                error, status = "Revisa los datos del formulario antes de guardar.", 422
            else:
                try:
                    self._apply(request, article, action, submitted)
                except WorkflowConflict as conflict:
                    error, status = str(conflict), 409
                except AgentAccessDenied:
                    error, status = "No se pudo guardar en este momento. Inténtalo de nuevo.", 503
                except InvalidDraft as invalid:
                    field = ".".join(map(str, invalid.path))
                    error = f"Revisa los datos del borrador{f' en {field}' if field else ''}."
                    status = 422
                else:
                    return _private(HttpResponseRedirect(reverse("admin:blog_editorialarticle_change", args=[article.pk])))
        history = article.revisions.select_related("created_by", "edited_by").prefetch_related(
            "decisions__actor",
        ).order_by("-number")
        context = {
            **self.admin_site.each_context(request),
            **(extra_context or {}),
            "opts": self.model._meta,
            "title": revision.payload["title"],
            "article": article,
            "revision": revision,
            "form": form,
            "editorial_guide": EDITORIAL_GUIDE,
            "article_outline": ARTICLE_OUTLINE,
            "schedule_form": schedule_form,
            "latest_job": latest_job,
            "pending": pending,
            "history": Paginator(history, 20).get_page(request.GET.get("history")),
            "error": error,
            "approved": article.state == EditorialArticle.State.APPROVED,
            "can_approve": article.state == EditorialArticle.State.DRAFT,
            "can_edit": article.state != EditorialArticle.State.ARCHIVED,
        }
        return _private(TemplateResponse(request, "admin/blog/editorialarticle/workspace.html", context, status=status))

    def _apply(self, request, article, action, form):
        args = (request.user, article.pk, form.cleaned_data["expected_revision"])
        if action == "save":
            save_working_draft(*args, form.changes())
            self.message_user(request, "Borrador guardado.", messages.SUCCESS)
        elif action == "approve":
            approve_revision(*args)
            self.message_user(request, "Revisión aprobada.", messages.SUCCESS)
        elif action == "approve_publish":
            approve_and_publish(*args)
            self.message_user(request, "Revisión aprobada y publicada.", messages.SUCCESS)
        elif action == "publish":
            publish_revision(*args)
            self.message_user(request, "Revisión publicada.", messages.SUCCESS)
        elif action == "schedule":
            schedule_publication(*args, form.cleaned_data["due_at"])
            self.message_user(request, "Publicación programada.", messages.SUCCESS)
        elif action == "cancel_schedule":
            cancel_publication(*args, form.cleaned_data["job_id"])
            self.message_user(request, "Publicación programada cancelada.", messages.SUCCESS)
        else:
            raise WorkflowConflict("La operación editorial no está disponible.")

    def preview(self, request, object_id, revision_id):
        article = self._article(request, object_id)
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        revision = get_object_or_404(article.revisions, pk=revision_id)
        return _private(TemplateResponse(request, "admin/blog/editorialarticle/preview.html", {
            **self.admin_site.each_context(request),
            "title": "Vista previa privada",
            "article": article,
            "revision": revision,
            "body": render_markdown(
                revision.payload["content"]["markdown"], allow_images=False, current_host=request.get_host(),
            ),
        }), referrer_policy="no-referrer")
