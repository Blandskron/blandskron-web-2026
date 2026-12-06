"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from django.urls import path

from . import views
from .feeds import blog_feed

app_name = "blog"

urlpatterns = [
    path("", views.blog_list, name="blog_list"),
    path("rss.xml", blog_feed, {"feed_type": "rss"}, name="rss_feed"),
    path("atom.xml", blog_feed, {"feed_type": "atom"}, name="atom_feed"),
    path("temas/<slug:kind>/<slug:slug>/", views.topic_detail, name="topic_detail"),
    path("autores/<slug:slug>/", views.author_detail, name="author_detail"),
    path("<slug:slug>/", views.post_detail, name="post_detail"),
]
