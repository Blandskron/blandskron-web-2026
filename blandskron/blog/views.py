"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from django.core.paginator import Paginator
from django.db.models import Case, Count, F, Q, TextField, When
from django.db.models.functions import Substr
from django.http import Http404, QueryDict
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from blandskron.seo import SITE_URL, structured_data

from .models import Post
from .public_catalog import MIN_TOPIC_POSTS, TOPIC_TYPES, public_author_profiles, topic_catalog
from .templatetags.blog_filters import render_article, text_excerpt


def _article_cards(public_posts):
    return (
        public_posts.select_related("category").prefetch_related("tags").defer("content")
        .annotate(preview_text=Case(
            When(summary="", then=Substr("content", 1, 2048)),
            default=F("summary"),
            output_field=TextField(),
        ))
        .order_by("-created_at", "-pk")
    )


def blog_list(request):
    posts = _article_cards(Post.objects.routable())
    query = request.GET.get("q", "").strip()[:120]
    category_slug = request.GET.get("category", "")[:50]
    tag_slug = request.GET.get("tag", "")[:50]
    if query:
        posts = posts.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(content__icontains=query))
    if category_slug:
        posts = posts.filter(category__slug=category_slug)
    if tag_slug:
        posts = posts.filter(tags__slug=tag_slug)
    page = Paginator(posts, 8).get_page(request.GET.get("page"))
    filters = QueryDict(mutable=True)
    filters.update({key: value for key, value in (
        ("q", query), ("category", category_slug), ("tag", tag_slug),
    ) if value})
    canonical_params = filters.copy()
    if page.number > 1:
        canonical_params["page"] = page.number
    canonical_path = reverse("blog:blog_list")
    if canonical_params:
        canonical_path += f"?{canonical_params.urlencode()}"

    categories, tags = list(topic_catalog("categoria")), list(topic_catalog("etiqueta"))
    return render(request, 'blog/list.html', {
        'posts': page,
        'page': page,
        'query': query,
        'category_slug': category_slug,
        'tag_slug': tag_slug,
        'blog_filters': filters,
        'canonical_url': f"{SITE_URL}{canonical_path}",
        'robots_directive': 'noindex, follow' if filters else 'index, follow',
        'categories': categories,
        'tags': tags,
        'indexed_topics': [
            (kind, topic) for kind, topics in (("categoria", categories), ("etiqueta", tags))
            for topic in topics if topic.public_count >= MIN_TOPIC_POSTS
        ],
        'page_title': 'Blog | Blandskron',
        'page_description': 'Artículos de Blandskron sobre tecnología, innovación, desarrollo y ciberseguridad.',
    })


def _archive(request, *, path, name, description, posts):
    page = Paginator(_article_cards(posts), 8).get_page(request.GET.get("page"))
    return render(request, "blog/list.html", {
        "posts": page, "page": page, "blog_filters": QueryDict(),
        "listing_name": name, "listing_description": description,
        "canonical_url": f"{SITE_URL}{path}" + (f"?page={page.number}" if page.number > 1 else ""),
        "page_title": f"{name} | Blog Blandskron", "page_description": description,
    })


def topic_detail(request, kind, slug):
    if kind not in TOPIC_TYPES:
        raise Http404
    topic = get_object_or_404(topic_catalog(kind, MIN_TOPIC_POSTS), slug=slug)
    field = "category" if kind == "categoria" else "tags"
    return _archive(
        request, path=reverse("blog:topic_detail", args=[kind, slug]), name=topic.name,
        description=f"Artículos publicados sobre {topic.name} en el blog de Blandskron.",
        posts=Post.objects.routable().filter(**{field: topic}),
    )


def author_detail(request, slug):
    profile = get_object_or_404(public_author_profiles(), slug=slug)
    return _archive(
        request, path=reverse("blog:author_detail", args=[slug]), name=profile.display_name,
        description=profile.bio or f"Artículos publicados por {profile.display_name} en el blog de Blandskron.",
        posts=Post.objects.routable().filter(author_id=profile.user_id),
    )


def _related_articles(post):
    tag_ids = [tag.pk for tag in post.tags.all()]
    category_match = Q(category_id=post.category_id) if post.category_id else Q(pk__in=[])
    return (
        Post.objects.routable().exclude(pk=post.pk)
        .annotate(shared_tags=Count("tags", filter=Q(tags__in=tag_ids)))
        .filter(category_match | Q(shared_tags__gt=0))
        .only("title", "slug").order_by("-shared_tags", "-created_at", "-pk")[:3]
    )


def post_detail(request, slug):
    post = get_object_or_404(Post.objects.routable().select_related("author__blog_profile", "category").prefetch_related("tags"), slug=slug)
    body, toc = render_article(post.content, current_host=request.get_host(), reading_aids=True)
    blog_url = f"{SITE_URL}{reverse('blog:blog_list')}"
    canonical = f"{SITE_URL}{reverse('blog:post_detail', args=[post.slug])}"
    description = post.summary or text_excerpt(body)
    profile = post.public_author
    author_url = reverse("blog:author_detail", args=[profile.slug]) if profile else ""
    author = {"@type": "Person", "name": profile.display_name, "url": f"{SITE_URL}{author_url}"} if profile else {
        "@type": "Organization", "name": "Blandskron",
    }
    metadata = structured_data({
        "@graph": [
            {
                "@type": "BlogPosting",
                "url": canonical,
                "mainEntityOfPage": canonical,
                "headline": post.title,
                "description": description,
                "datePublished": post.created_at.isoformat(),
                "dateModified": post.updated_at.isoformat(),
                "author": author,
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Blog", "item": blog_url},
                    {"@type": "ListItem", "position": 2, "name": post.title, "item": canonical},
                ],
            },
        ],
    })
    return render(request, 'blog/detail.html', {
        'post': post,
        'article_body': body,
        'article_toc': toc,
        'author_name': author["name"],
        'author_url': author_url,
        'related_articles': _related_articles(post),
        'page_title': f'{post.title} | Blog Blandskron',
        'page_description': description,
        'canonical_url': canonical,
        'og_type': 'article',
        'structured_data': metadata,
    })
