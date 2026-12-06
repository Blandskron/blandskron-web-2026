"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from uuid import uuid4

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_slug
from django.db import models
from django.utils.text import slugify
from django.utils import timezone

class Tag(models.Model):
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug: self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self): return self.name


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "categoría"
        verbose_name_plural = "categorías"

    def __str__(self):
        return self.name


class PostQuerySet(models.QuerySet):
    def routable(self):
        # Django's <slug:slug> converter only accepts nonempty ASCII slugs.
        return self.filter(withdrawn_at__isnull=True).exclude(
            models.Q(slug="") | models.Q(slug__regex=r"[^a-zA-Z0-9_-]"),
        )


class AuthorProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blog_profile")
    display_name = models.CharField("nombre público", max_length=120)
    slug = models.SlugField("identificador público", unique=True)
    bio = models.TextField("biografía pública", max_length=600, blank=True)
    is_public = models.BooleanField("publicar perfil y firma", default=False)

    class Meta:
        verbose_name = "perfil público de autor"
        verbose_name_plural = "perfiles públicos de autor"

    def __str__(self):
        return self.display_name

    def save(self, *args, **kwargs):
        validate_slug(self.slug)
        super().save(*args, **kwargs)


class Post(models.Model):
    """Published projection used by the public site and the existing admin."""

    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    summary = models.CharField(max_length=320, blank=True)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(
        verbose_name="Contenido (Markdown)",
        help_text="Escribe en Markdown puro. Soporta LaTeX ($$) y código Python (```python)."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True, editable=False)
    tags = models.ManyToManyField(Tag, blank=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="posts")
    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Artículo"
        verbose_name_plural = "Artículos"

    def __str__(self): return self.title

    @property
    def public_author(self):
        profile = getattr(self.author, "blog_profile", None)
        return profile if profile and profile.is_public else None

    def save(self, *args, **kwargs):
        if not self.slug:
            max_length = self._meta.get_field("slug").max_length
            self.slug = slugify(self.title)[:max_length].rstrip("-_") or f"articulo-{uuid4().hex}"
        validate_slug(self.slug)
        super().save(*args, **kwargs)


class EditorialAgent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    label = models.SlugField(max_length=100, unique=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)
    can_read_drafts = models.BooleanField(default=True)
    can_write_drafts = models.BooleanField(default=True)
    rest_rate_window = models.DateTimeField(null=True, editable=False)
    rest_rate_count = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        verbose_name = "agente editorial"
        verbose_name_plural = "agentes editoriales"

    def __str__(self):
        return self.label


class EditorialAgentCredential(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    agent = models.ForeignKey(EditorialAgent, on_delete=models.CASCADE)
    audience = models.CharField(max_length=255)
    token_digest = models.CharField(max_length=64, unique=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True, help_text="Vacío si la clave no caduca.")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "clave API editorial"
        verbose_name_plural = "claves API editoriales"


class EditorialArticle(models.Model):
    class State(models.TextChoices):
        DRAFT = "draft", "Borrador"
        APPROVED = "approved", "Aprobado"
        PUBLISHED = "published", "Publicado"
        ARCHIVED = "archived", "Archivado"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner_principal = models.ForeignKey(EditorialAgent, null=True, blank=True, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    public_post = models.OneToOneField(Post, null=True, blank=True, on_delete=models.SET_NULL)
    state = models.CharField(max_length=12, choices=State, default=State.DRAFT)
    working_revision_number = models.PositiveIntegerField(default=1)
    published_revision_number = models.PositiveIntegerField(null=True, blank=True)
    legacy = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "artículo"
        verbose_name_plural = "artículos"
        permissions = [
            ("author_editorialarticle", "Crear y editar sus borradores editoriales"),
            ("review_editorialarticle", "Revisar y aprobar borradores editoriales"),
            ("publish_editorialarticle", "Publicar y programar revisiones aprobadas"),
        ]

    def __str__(self):
        return str(self.pk)


class MediaAsset(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    label = models.CharField("nombre", max_length=160)
    image = models.BinaryField(editable=False)
    width = models.PositiveIntegerField(editable=False)
    height = models.PositiveIntegerField(editable=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("label", "pk")
        verbose_name = "medio privado"
        verbose_name_plural = "medios privados"

    def __str__(self):
        return self.label


class ArticleRevision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    article = models.ForeignKey(EditorialArticle, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    schema_version = models.CharField(max_length=8, default="1")
    payload = models.JSONField()
    created_by = models.ForeignKey(EditorialAgent, null=True, blank=True, on_delete=models.PROTECT)
    edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["article", "number"], name="blog_article_revision_number"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Las revisiones editoriales son inmutables.")
        return super().save(*args, **kwargs)


class EditorialDecision(models.Model):
    class Action(models.TextChoices):
        APPROVED = "approved", "Aprobada"
        PUBLISHED = "published", "Publicada"
        ARCHIVED = "archived", "Archivada"
        RESTORED = "restored", "Restaurada como borrador"

    revision = models.ForeignKey(ArticleRevision, on_delete=models.CASCADE, related_name="decisions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=12, choices=Action)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")
        constraints = [
            models.UniqueConstraint(fields=["revision", "action"], name="blog_editorial_revision_decision"),
        ]


class PublicationJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Programada"
        COMPLETED = "completed", "Publicada"
        CANCELLED = "cancelled", "Cancelada"
        FAILED = "failed", "Fallida"

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    article = models.ForeignKey(EditorialArticle, on_delete=models.CASCADE, related_name="publication_jobs")
    revision = models.ForeignKey(ArticleRevision, on_delete=models.CASCADE)
    scheduled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    due_at = models.DateTimeField()
    next_attempt_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["article"], condition=models.Q(status="pending"), name="blog_one_pending_publication",
            ),
        ]
        indexes = [models.Index(fields=["status", "next_attempt_at"], name="blog_publication_due")]


class DraftMutation(models.Model):
    agent = models.ForeignKey(EditorialAgent, on_delete=models.CASCADE)
    operation = models.CharField(max_length=12)
    resource = models.CharField(max_length=36, blank=True)
    key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    revision = models.ForeignKey(ArticleRevision, null=True, on_delete=models.CASCADE)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "operation", "resource", "key"],
                name="blog_draft_mutation_identity",
            ),
        ]
