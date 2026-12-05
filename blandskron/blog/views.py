"""
Blandskron — Open Project

Este código forma parte de un proyecto abierto de uso profesional y educativo.
Puede ser utilizado, modificado y distribuido libremente.

Si utilizas este código en proyectos públicos o comerciales,
se agradece mantener los créditos originales.

https://blandskron.com
"""

from django.core.paginator import Paginator
from django.db.models import Case, F, Q, TextField, When
from django.db.models.functions import Substr
from django.http import QueryDict
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from blandskron.seo import SITE_URL, structured_data

from .models import Category, Post, Tag
from .templatetags.blog_filters import render_article, text_excerpt


def blog_list(request):
    public_posts = Post.objects.routable()
    posts = (
        public_posts.select_related("category").prefetch_related("tags").defer("content")
        .annotate(preview_text=Case(
            When(summary="", then=Substr("content", 1, 2048)),
            default=F("summary"),
            output_field=TextField(),
        ))
        .order_by("-created_at", "-pk")
    )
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

    return render(request, 'blog/list.html', {
        'posts': page,
        'page': page,
        'query': query,
        'category_slug': category_slug,
        'tag_slug': tag_slug,
        'blog_filters': filters,
        'canonical_url': f"{SITE_URL}{canonical_path}",
        'robots_directive': 'noindex, follow' if filters else 'index, follow',
        'categories': Category.objects.filter(posts__in=public_posts).distinct(),
        'tags': Tag.objects.filter(post__in=public_posts).distinct().order_by("name"),
        'page_title': 'Blog | Blandskron',
        'page_description': 'Artículos de Blandskron sobre tecnología, innovación, desarrollo y ciberseguridad.',
    })


def post_detail(request, slug):
    post = get_object_or_404(Post.objects.routable().select_related("author", "category"), slug=slug)
    body, toc = render_article(post.content, current_host=request.get_host(), reading_aids=True)
    blog_url = f"{SITE_URL}{reverse('blog:blog_list')}"
    canonical = f"{SITE_URL}{reverse('blog:post_detail', args=[post.slug])}"
    description = post.summary or text_excerpt(body)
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
                "author": {"@type": "Person", "name": post.author.username},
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
        'page_title': f'{post.title} | Blog Blandskron',
        'page_description': description,
        'canonical_url': canonical,
        'og_type': 'article',
        'structured_data': metadata,
    })
