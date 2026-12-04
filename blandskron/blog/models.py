"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from uuid import uuid4

from django.contrib.auth.models import User
from django.core.validators import validate_slug
from django.db import models
from django.utils.text import slugify

class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug: self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self): return self.name

class PostQuerySet(models.QuerySet):
    def routable(self):
        # Django's <slug:slug> converter only accepts nonempty ASCII slugs.
        return self.exclude(models.Q(slug="") | models.Q(slug__regex=r"[^a-zA-Z0-9_-]"))


class Post(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(
        verbose_name="Contenido (Markdown)",
        help_text="Escribe en Markdown puro. Soporta LaTeX ($$) y código Python (```python)."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    tags = models.ManyToManyField(Tag, blank=True)
    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Artículo"
        verbose_name_plural = "Artículos"

    def __str__(self): return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            max_length = self._meta.get_field("slug").max_length
            self.slug = slugify(self.title)[:max_length].rstrip("-_") or f"articulo-{uuid4().hex}"
        validate_slug(self.slug)
        super().save(*args, **kwargs)
