import re

from django.http import HttpResponse
from django.urls import reverse
from django.utils.feedgenerator import Atom1Feed, Rss201rev2Feed
from django.utils.html import escape
from django.views.decorators.http import require_safe

from blandskron.seo import SITE_URL

from .models import Post
from .templatetags.blog_filters import render_markdown, text_excerpt


INVALID_XML_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


@require_safe
def blog_feed(request, feed_type):
    generator = {"rss": Rss201rev2Feed, "atom": Atom1Feed}[feed_type]
    description = "Artículos de Blandskron sobre tecnología, innovación y desarrollo."
    feed = generator(
        title="Blog Blandskron",
        link=f"{SITE_URL}{reverse('blog:blog_list')}",
        description=description,
        subtitle=description,
        language="es-CL",
        author_name="Blandskron",
        feed_url=f"{SITE_URL}{reverse(f'blog:{feed_type}_feed')}",
    )
    posts = Post.objects.routable().select_related("author__blog_profile").order_by("-created_at", "-pk")[:20]
    for post in posts:
        url = f"{SITE_URL}{reverse('blog:post_detail', args=[post.slug])}"
        summary = post.summary or text_excerpt(render_markdown(post.content[:2000], allow_images=False), length=320)
        profile = post.public_author
        feed.add_item(
            title=INVALID_XML_CHARACTERS.sub("", post.title),
            link=url,
            description=escape(INVALID_XML_CHARACTERS.sub("", summary)),
            unique_id=url,
            unique_id_is_permalink=True,
            author_name=INVALID_XML_CHARACTERS.sub("", profile.display_name if profile else "Blandskron"),
            pubdate=post.created_at,
            updateddate=post.updated_at,
        )
    return HttpResponse(feed.writeString("utf-8"), content_type=feed.content_type)
