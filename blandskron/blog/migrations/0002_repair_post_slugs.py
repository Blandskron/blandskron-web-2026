from django.db import migrations, models


def repair_post_slugs(apps, schema_editor):
    post = apps.get_model("blog", "Post")
    posts = post.objects.using(schema_editor.connection.alias)
    invalid_slugs = models.Q(slug="") | models.Q(slug__regex=r"[^a-zA-Z0-9_-]")
    invalid_posts = list(posts.filter(invalid_slugs).order_by("pk").values_list("pk", flat=True))

    for pk in invalid_posts:
        base_slug = f"articulo-{pk}"
        slug = base_slug
        suffix = 2
        while posts.filter(slug=slug).exists():
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        posts.filter(pk=pk).update(slug=slug)


class Migration(migrations.Migration):
    dependencies = [("blog", "0001_initial")]

    operations = [
        # Keep the repaired URLs if the application is rolled back.
        migrations.RunPython(repair_post_slugs, migrations.RunPython.noop),
    ]
