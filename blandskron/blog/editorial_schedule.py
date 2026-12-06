from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from .drafts import InvalidDraft, draft_transaction
from .editorial_permissions import can_publish
from .editorial_workflow import (
    WorkflowConflict,
    _check_publication,
    _locked_revision,
    cancel_pending_publications,
    publish_approved_revision,
    require_approval,
)
from .models import EditorialArticle, PublicationJob


SANTIAGO = ZoneInfo("America/Santiago")
MAX_ATTEMPTS = 5
Status = PublicationJob.Status


def santiago_instants(wall_time: datetime):
    """Return the UTC instants that round-trip to a naive Santiago wall time."""
    candidates = [wall_time.replace(tzinfo=SANTIAGO, fold=fold).astimezone(UTC) for fold in (0, 1)]
    return sorted({
        candidate for candidate in candidates
        if candidate.astimezone(SANTIAGO).replace(tzinfo=None) == wall_time
    })


def schedule_publication(actor, article_id, expected_revision, due_at):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision, permission=can_publish)
        require_approval(article, revision)
        if timezone.is_naive(due_at) or due_at <= timezone.now():
            raise WorkflowConflict("Elige una fecha y hora de publicación futura.")
        _check_publication(article, revision)
        current = article.publication_jobs.filter(status=Status.PENDING).first()
        if (
            current and current.revision_id == revision.pk
            and current.due_at == due_at and current.scheduled_by_id == actor.pk
        ):
            return current
        cancel_pending_publications(article, "Se reprogramó la publicación.")
        return article.publication_jobs.create(
            revision=revision, scheduled_by=actor, due_at=due_at, next_attempt_at=due_at,
        )


def cancel_publication(actor, article_id, expected_revision, job_id):
    with draft_transaction():
        article, revision = _locked_revision(actor, article_id, expected_revision, permission=can_publish)
        updated = article.publication_jobs.filter(pk=job_id, revision=revision, status=Status.PENDING).update(
            status=Status.CANCELLED, finished_at=timezone.now(), last_error="Se canceló desde el panel.",
        )
        if not updated:
            raise WorkflowConflict("La programación cambió. Recarga el artículo antes de continuar.")


def due_publications(now, limit):
    return list(PublicationJob.objects.filter(
        status=Status.PENDING, next_attempt_at__lte=now, due_at__lte=now,
    ).order_by("next_attempt_at", "pk").values_list("article_id", "pk")[:limit])


def process_publication(article_id, job_id, now):
    with draft_transaction():
        # Keep the same lock order as panel operations.
        article = EditorialArticle.objects.select_for_update().filter(pk=article_id).first()
        job = PublicationJob.objects.select_for_update().select_related("revision").filter(
            pk=job_id, article_id=article_id, status=Status.PENDING, due_at__lte=now, next_attempt_at__lte=now,
        ).first()
        if job is None:
            return "skipped"

        actor = get_user_model().objects.select_for_update().filter(pk=job.scheduled_by_id).first()
        if not actor or not can_publish(actor):
            job.status = Status.CANCELLED
            job.last_error = "La cuenta que programó la publicación perdió autorización."
        elif (
            article.legacy or article.state != EditorialArticle.State.APPROVED
            or job.revision.article_id != article.pk or job.revision.number != article.working_revision_number
        ):
            job.status = Status.CANCELLED
            job.last_error = "La revisión programada ya no es la revisión aprobada de trabajo."
        else:
            job.attempts += 1
            try:
                # Roll back all publication writes before recording a failed attempt.
                with transaction.atomic():
                    publish_approved_revision(actor, article, job.revision)
            except OperationalError:
                job.status = Status.FAILED if job.attempts >= MAX_ATTEMPTS else Status.PENDING
                job.last_error = "La base de datos no pudo completar la publicación."
                if job.status == Status.PENDING:
                    job.next_attempt_at = now + timedelta(seconds=60 * 2 ** (job.attempts - 1))
            except WorkflowConflict as error:
                job.status = Status.FAILED
                job.last_error = str(error)
            except (InvalidDraft, IntegrityError):
                job.status = Status.FAILED
                job.last_error = "Revisa los datos de la revisión antes de volver a programarla."
            else:
                job.status = Status.COMPLETED
                job.last_error = ""
        job.finished_at = None if job.status == Status.PENDING else now
        job.save(update_fields=["status", "attempts", "last_error", "finished_at", "next_attempt_at"])
        return "retry" if job.status == Status.PENDING else job.status.value
