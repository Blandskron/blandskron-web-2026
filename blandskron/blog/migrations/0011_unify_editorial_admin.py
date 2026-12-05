import re

from django.db import migrations


def adopt_public_articles(apps, schema_editor):
    Post = apps.get_model("blog", "Post")
    Article = apps.get_model("blog", "EditorialArticle")
    database = schema_editor.connection.alias
    posts = Post.objects.using(database).select_related("editorialarticle").prefetch_related("tags")
    for post in posts.iterator(chunk_size=200):
        article = getattr(post, "editorialarticle", None)
        if (article and not article.legacy) or not re.fullmatch(r"[A-Za-z0-9_-]+", post.slug):
            continue
        if article is None:
            article = Article.objects.using(database).create(
                author_id=post.author_id, public_post_id=post.pk, legacy=True,
                created_at=post.created_at, updated_at=post.updated_at,
            )
        payload = {
            "title": post.title,
            "slug": post.slug,
            "language": "es-CL",
            "content": {"format": "markdown", "markdown": post.content},
            "tagIds": sorted(str(tag.pk) for tag in post.tags.all()),
            "references": [],
        }
        if post.summary:
            payload["summary"] = post.summary
        if post.category_id:
            payload["categoryId"] = str(post.category_id)
        previous = article.revisions.order_by("-number").first()
        if previous is None or previous.payload != payload:
            previous = article.revisions.create(
                number=previous.number + 1 if previous else 1, payload=payload, created_at=post.updated_at,
            )
        Article.objects.using(database).filter(pk=article.pk).update(
            author_id=post.author_id, legacy=False, state="published", owner_principal_id=None,
            working_revision_number=previous.number, published_revision_number=previous.number,
            updated_at=post.updated_at,
        )


class Migration(migrations.Migration):
    dependencies = [("blog", "0010_publication_jobs")]
    operations = [
        migrations.RunPython(adopt_public_articles, migrations.RunPython.noop),
        migrations.AlterModelOptions(
            name="editorialarticle",
            options={"verbose_name": "artículo", "verbose_name_plural": "artículos"},
        ),
    ]
