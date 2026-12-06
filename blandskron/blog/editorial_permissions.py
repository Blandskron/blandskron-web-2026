from django.db.models import Exists, OuterRef, Q

from .models import ArticleRevision, EditorialArticle


def can_manage_editorial(user):
    return user.is_active and user.is_staff and user.is_superuser


def _has_permission(user, codename):
    return user.is_active and user.is_staff and user.has_perm(f"blog.{codename}_editorialarticle")


def can_author(user):
    return _has_permission(user, "author")


def can_review(user):
    return _has_permission(user, "review")


def can_publish(user):
    return _has_permission(user, "publish")


def can_view_articles(user):
    return can_review(user) or can_author(user) or can_publish(user)


def _human_origin(article_id):
    return ArticleRevision.objects.filter(article_id=article_id, number=1, created_by__isnull=True)


def visible_articles(user, articles):
    articles = articles.filter(legacy=False)
    if can_review(user):
        return articles
    scope = Q(pk__in=[])
    if can_author(user):
        scope |= Q(author_id=user.pk) & Q(Exists(_human_origin(OuterRef("pk"))))
    if can_publish(user):
        scope |= Q(state__in=(EditorialArticle.State.APPROVED, EditorialArticle.State.PUBLISHED))
    return articles.filter(scope)


def can_edit_drafts(user):
    return can_review(user) or can_author(user)


def can_edit_article(user, article):
    if can_manage_editorial(user):
        return article.state != EditorialArticle.State.ARCHIVED
    if article.state != EditorialArticle.State.DRAFT:
        return False
    return can_review(user) or (
        can_author(user) and article.author_id == user.pk and _human_origin(article.pk).exists()
    )


def visible_revisions(user, article):
    revisions = article.revisions.all()
    if can_review(user) or (
        can_author(user) and article.author_id == user.pk and _human_origin(article.pk).exists()
    ):
        return revisions
    return revisions.filter(number=article.working_revision_number)
