from datetime import datetime
from difflib import unified_diff
from json import dumps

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
from .editorial_media import media_references
from .editorial_permissions import (
    can_author, can_edit_article, can_edit_drafts, can_manage_editorial, can_publish, can_review, can_view_articles,
    visible_articles, visible_revisions,
)
from .editorial_schedule import SANTIAGO, cancel_publication, santiago_instants, schedule_publication
from .editorial_workflow import (
    WorkflowConflict,
    approve_and_publish,
    approve_revision,
    archive_publication,
    create_human_draft,
    publish_revision,
    restore_as_draft,
    save_working_draft,
    working_revision,
)
from .models import ArticleRevision, Category, EditorialArticle, MediaAsset, PublicationJob, Tag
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


class CompareRevisionsForm(forms.Form):
    before = forms.TypedChoiceField(label="Revisión base", coerce=int)
    after = forms.TypedChoiceField(label="Comparar con", coerce=int)

    def __init__(self, numbers, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.choices = [(number, f"Revisión {number}") for number in numbers]

    def clean(self):
        data = super().clean()
        if "before" in data and data["before"] == data.get("after"):
            raise forms.ValidationError("Selecciona dos revisiones distintas.")
        return data


class EditDraftForm(RevisionForm):
    title = forms.CharField(label="Título", max_length=200)
    summary = forms.CharField(label="Resumen", max_length=320, required=False)
    slug = forms.SlugField(label="Slug", max_length=50, required=False)
    language = forms.CharField(label="Idioma", max_length=64)
    markdown = forms.CharField(label="Markdown", max_length=100000, required=False, strip=False, widget=forms.Textarea)
    category = forms.ModelChoiceField(label="Categoría", queryset=Category.objects.all(), required=False)
    tags = forms.ModelMultipleChoiceField(label="Etiquetas", queryset=Tag.objects.order_by("name"), required=False)
    hero_asset = forms.ModelChoiceField(
        label="Portada privada", queryset=MediaAsset.objects.only("label"), required=False,
        help_text="Las imágenes privadas se muestran en la vista previa del panel.",
    )
    hero_alt = forms.CharField(label="Texto alternativo de la portada", max_length=300, required=False)
    blocks = forms.JSONField(
        label="Bloques especiales (JSON)", required=False, widget=forms.Textarea(attrs={"rows": 4}),
        help_text='Para una imagen privada, usa type "image", id, assetId (UUID del catálogo) y textAlternative.',
    )

    def __init__(self, revision, *args, allow_private_media=True, **kwargs):
        self.payload = revision.payload if revision else {
            "title": "", "language": "es-CL", "tagIds": [], "content": {"format": "markdown", "markdown": ""},
        }
        content = self.payload["content"]
        hero = self.payload.get("hero", {})
        super().__init__(*args, initial={
            "expected_revision": revision.pk if revision else None,
            "title": self.payload["title"],
            "summary": self.payload.get("summary", ""),
            "slug": self.payload.get("slug", ""),
            "language": self.payload["language"],
            "markdown": content["markdown"],
            "category": self.payload.get("categoryId"),
            "tags": self.payload["tagIds"],
            "hero_asset": hero.get("assetId"),
            "hero_alt": hero.get("alt", ""),
            "blocks": content.get("blocks"),
        }, **kwargs)
        self.fields["slug"].disabled = revision is not None and revision.article.published_revision_number is not None
        if not allow_private_media:
            del self.fields["hero_asset"], self.fields["hero_alt"]
            if next(media_references(self.payload), None):
                del self.fields["blocks"]

    def clean(self):
        data = super().clean()
        if data.get("hero_asset") and not data.get("hero_alt"):
            self.add_error("hero_alt", "Describe la imagen de portada.")
        return data

    def changes(self):
        data = self.cleaned_data
        content = {**self.payload["content"], "markdown": data["markdown"]}
        if "blocks" in data:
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
        if "hero_asset" in data:
            asset = data["hero_asset"]
            changes["hero"] = {"assetId": str(asset.pk), "alt": data["hero_alt"]} if asset else None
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


def _revision_lines(payload):
    content = payload["content"]
    metadata = {**payload, "content": {key: value for key, value in content.items() if key != "markdown"}}
    return [
        *dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True).splitlines(),
        "", "Markdown", *content["markdown"].split("\n"),
    ]


class EditorialArticleAdmin(admin.ModelAdmin):
    list_display = ("revision_title", "author", "owner_principal", "state", "updated_at")
    list_filter = ("state",)
    search_fields = ("working_title", "author__username", "owner_principal__label")
    list_select_related = ("author", "owner_principal")
    ordering = ("-updated_at",)

    def has_module_permission(self, request):
        return can_view_articles(request.user)

    def has_view_permission(self, request, obj=None):
        if obj is None:
            return can_view_articles(request.user)
        return visible_articles(request.user, EditorialArticle.objects.filter(pk=obj.pk)).exists()

    def has_change_permission(self, request, obj=None):
        return can_edit_drafts(request.user) if obj is None else can_edit_article(request.user, obj)

    def has_add_permission(self, request):
        return can_author(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        current_title = ArticleRevision.objects.filter(
            article_id=OuterRef("pk"), number=OuterRef("working_revision_number"),
        ).annotate(title_text=KeyTextTransform("title", "payload")).values("title_text")
        return visible_articles(request.user, super().get_queryset(request)).annotate(working_title=Subquery(current_title))

    @admin.display(description="Título", ordering="working_title")
    def revision_title(self, article):
        return article.working_title

    def get_urls(self):
        return [
            path(
                "<uuid:object_id>/comparar/", self.admin_site.admin_view(self.compare),
                name="blog_editorialarticle_compare",
            ),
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
        manages = can_manage_editorial(request.user)
        form = NewDraftForm(None, request.POST if request.method == "POST" else None, allow_private_media=manages)
        if not manages:
            form.fields["author"].queryset = form.fields["author"].queryset.filter(pk=request.user.pk)
            form.fields["author"].disabled = True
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
            "can_manage_media": manages,
            "editorial_guide": EDITORIAL_GUIDE,
            "article_outline": ARTICLE_OUTLINE,
        }, status=status))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        article = self._article(request, object_id)
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        revision = working_revision(article)
        manages = can_manage_editorial(request.user)
        editable = can_edit_article(request.user, article)
        form = EditDraftForm(revision, allow_private_media=manages)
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
                form = EditDraftForm(revision, request.POST, allow_private_media=manages)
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
        history = visible_revisions(request.user, article).select_related("created_by", "edited_by").prefetch_related(
            "decisions__actor",
        ).order_by("-number")
        has_private_media = next(media_references(revision.payload), None) is not None
        approved = article.state == EditorialArticle.State.APPROVED
        publicly_visible = article.public_post_id is not None and article.public_post.withdrawn_at is None
        history_page = Paginator(history, 20).get_page(request.GET.get("history"))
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
            "history": history_page,
            "can_compare": history_page.paginator.count > 1,
            "error": error,
            "can_publish": approved and can_publish(request.user),
            "can_approve": can_review(request.user) and article.state == EditorialArticle.State.DRAFT and not has_private_media,
            "can_approve_publish": manages,
            "has_private_media": has_private_media,
            "can_manage_media": manages,
            "can_edit": editable,
            "publicly_visible": publicly_visible,
            "can_archive": manages and publicly_visible,
            "can_restore": manages and article.state == EditorialArticle.State.ARCHIVED,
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
        elif action == "archive":
            archive_publication(*args)
            self.message_user(request, "Publicación archivada.", messages.SUCCESS)
        elif action == "restore":
            restore_as_draft(*args)
            self.message_user(request, "Se creó un borrador privado desde la última publicación.", messages.SUCCESS)
        elif action == "schedule":
            schedule_publication(*args, form.cleaned_data["due_at"])
            self.message_user(request, "Publicación programada.", messages.SUCCESS)
        elif action == "cancel_schedule":
            cancel_publication(*args, form.cleaned_data["job_id"])
            self.message_user(request, "Publicación programada cancelada.", messages.SUCCESS)
        else:
            raise WorkflowConflict("La operación editorial no está disponible.")

    def compare(self, request, object_id):
        article = self._article(request, object_id)
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        revisions = visible_revisions(request.user, article)
        numbers = list(revisions.order_by("-number").values_list("number", flat=True))
        form = CompareRevisionsForm(numbers, request.GET or None, initial={
            "before": numbers[1] if len(numbers) > 1 else None, "after": next(iter(numbers), None),
        })
        context = {**self.admin_site.each_context(request), "title": "Comparar revisiones", "article": article,
                   "form": form, "can_compare": len(numbers) > 1}
        status = 200
        if form.is_bound:
            if form.is_valid():
                before, after = form.cleaned_data["before"], form.cleaned_data["after"]
                payloads = {revision.number: revision.payload for revision in revisions.filter(number__in=(before, after))}
                if before not in payloads or after not in payloads:
                    raise Http404
                left, right = _revision_lines(payloads[before]), _revision_lines(payloads[after])
                context.update(before=before, after=after, compared=True)
                if max(len(left), len(right)) <= 2500:
                    context["diff"] = "\n".join(unified_diff(
                        left, right, f"Revisión {before}", f"Revisión {after}", lineterm="",
                    ))
                else:
                    context["snapshots"] = ("\n".join(left), "\n".join(right))
            else:
                status = 422
        return _private(TemplateResponse(request, "admin/blog/editorialarticle/compare.html", context, status=status))

    def preview(self, request, object_id, revision_id):
        article = self._article(request, object_id)
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        revision = get_object_or_404(visible_revisions(request.user, article), pk=revision_id)
        references = list(media_references(revision.payload)) if can_manage_editorial(request.user) else []
        return _private(TemplateResponse(request, "admin/blog/editorialarticle/preview.html", {
            **self.admin_site.each_context(request),
            "title": "Vista previa privada",
            "article": article,
            "revision": revision,
            "hero": next(((asset_id, alt) for path, asset_id, alt in references if path == ("hero",)), None),
            "images": [(asset_id, alt) for path, asset_id, alt in references if path != ("hero",)],
            "body": render_markdown(
                revision.payload["content"]["markdown"], allow_images=False, current_host=request.get_host(),
            ),
        }), referrer_policy="no-referrer")
