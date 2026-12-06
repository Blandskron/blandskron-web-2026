from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from .editorial_admin import _private
from .editorial_media import clean_image
from .editorial_permissions import can_manage_editorial
from .models import MediaAsset


class MediaAssetUploadForm(forms.ModelForm):
    upload = forms.FileField(
        label="Imagen",
        help_text="JPEG, PNG o WebP estático de hasta 5 MB. Se guarda como WebP sin los metadatos del archivo original.",
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )

    class Meta:
        model = MediaAsset
        fields = ("label",)

    def clean_upload(self):
        return clean_image(self.cleaned_data["upload"])


class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ("label", "id", "width", "height", "created_at")
    search_fields = ("label",)
    readonly_fields = ("id", "width", "height", "created_at", "created_by", "image_link")
    actions = None

    def has_module_permission(self, request):
        return can_manage_editorial(request.user)

    def has_view_permission(self, request, obj=None):
        return can_manage_editorial(request.user)

    has_add_permission = has_change_permission = has_view_permission

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).defer("image")

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = MediaAssetUploadForm
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        return ("label", "upload") if obj is None else ("label", *self.readonly_fields)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.image, obj.width, obj.height = form.cleaned_data["upload"]
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def get_urls(self):
        return [
            path("<uuid:asset_id>/imagen/", self.admin_site.admin_view(self.image), name="blog_mediaasset_image"),
            *super().get_urls(),
        ]

    @admin.display(description="Imagen")
    def image_link(self, obj):
        return format_html('<a href="{}">Ver imagen privada</a>', reverse("admin:blog_mediaasset_image", args=[obj.pk]))

    def image(self, request, asset_id):
        if not self.has_view_permission(request):
            raise PermissionDenied
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        asset = get_object_or_404(MediaAsset.objects.only("image"), pk=asset_id)
        response = HttpResponse(bytes(asset.image) if request.method == "GET" else b"", content_type="image/webp")
        response["Content-Length"] = str(len(asset.image))
        response["X-Content-Type-Options"] = "nosniff"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        return _private(response, referrer_policy="no-referrer")
