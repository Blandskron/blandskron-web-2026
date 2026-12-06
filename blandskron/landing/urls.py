from django.urls import path
from django.views.generic import RedirectView

from .views import accessibility, capability_page, cookies_policy, credential_list, home, maintenance, offline, privacy_policy, project_detail, terms_and_conditions

app_name = "landing"

urlpatterns = [
    path("", home, name="home"),
    path(
        "privacidad/",
        RedirectView.as_view(pattern_name="landing:privacy_policy", permanent=True),
        name="privacy_policy_legacy",
    ),
    path("politica-de-privacidad", privacy_policy, name="privacy_policy"),
    path("terminos-y-condiciones", terms_and_conditions, name="terms_and_conditions"),
    path("politica-de-cookies", cookies_policy, name="cookies_policy"),
    path("accesibilidad", accessibility, name="accessibility"),
    path("credenciales/", credential_list, name="credential_list"),
    path("capacidades/<slug:slug>", capability_page, name="capability_page"),
    path("proyectos/<slug:slug>/", project_detail, name="project_detail"),
    path("mantenimiento/", maintenance, name="maintenance"),
    path("offline/", offline, name="offline"),
]
