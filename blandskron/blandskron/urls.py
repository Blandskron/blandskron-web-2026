from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from blog.editorial_mcp import mcp_endpoint
from blog.editorial_discovery import agent_manifest, draft_schema

from landing.views import (
    error_403,
    error_404,
    error_500,
    humans_txt,
    llm_txt,
    robots_txt,
    security_txt,
    sitemap_xml,
)

handler403 = "landing.views.error_403"
handler404 = "landing.views.error_404"
handler500 = "landing.views.error_500"

urlpatterns = [
    path("robots.txt", robots_txt, name="robots_txt"),
    path("llm.txt", llm_txt, name="llm_txt"),
    path("llms.txt", llm_txt, name="llms_txt"),
    path(".well-known/blandskron-editorial.json", agent_manifest, name="editorial_manifest"),
    path("editorial/draft.schema.json", draft_schema, name="editorial_draft_schema"),
    path("sitemap.xml", sitemap_xml, name="sitemap_xml"),
    path("humans.txt", humans_txt, name="humans_txt"),
    path(".well-known/security.txt", security_txt, name="security_txt"),
    path(f"{settings.DJANGO_ADMIN_PATH}/", admin.site.urls),
    path("api/editorial/v1/", include("blog.editorial_api")),
    path("mcp", mcp_endpoint, name="editorial_mcp"),
    path("", include("landing.urls")),
    path("blog/", include("blog.urls")),
]
