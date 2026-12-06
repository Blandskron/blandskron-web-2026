from django.db.models import Count, Q

from .models import AuthorProfile, Category, Post, Tag


MIN_TOPIC_POSTS = 3
TOPIC_TYPES = {
    "categoria": (Category, "posts"),
    "etiqueta": (Tag, "post"),
}


def topic_catalog(kind, minimum=1):
    model, relation = TOPIC_TYPES[kind]
    visible_posts = Q(**{f"{relation}__in": Post.objects.routable()})
    return model.objects.annotate(public_count=Count(relation, filter=visible_posts)).filter(
        public_count__gte=minimum,
    ).exclude(Q(slug="") | Q(slug__regex=r"[^a-zA-Z0-9_-]")).order_by("name", "pk")


def public_author_profiles():
    return AuthorProfile.objects.filter(is_public=True, user__post__in=Post.objects.routable()).distinct().order_by("slug")
