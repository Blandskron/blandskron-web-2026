from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError
from django.utils import timezone

from blog.agent_access import AgentAccessDenied
from blog.editorial_schedule import due_publications, process_publication


class Command(BaseCommand):
    help = "Procesa un lote de publicaciones editoriales programadas y vencidas."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100, help="Tamaño máximo del lote (1 a 1000).")

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 1000:
            raise CommandError("El tamaño del lote debe estar entre 1 y 1000.")
        now = timezone.now()
        try:
            jobs = due_publications(now, limit)
        except OperationalError:
            raise CommandError("No se pudo consultar la cola. Repite el comando.") from None

        results = Counter()
        for article_id, job_id in jobs:
            try:
                results[process_publication(article_id, job_id, now)] += 1
            except (AgentAccessDenied, OperationalError):
                # An unavailable transaction leaves the job intact for the next run.
                results["unavailable"] += 1
        self.stdout.write(
            f"Publicadas {results['completed']} · Reintentos {results['retry']} · "
            f"Canceladas {results['cancelled']} · Fallidas {results['failed']} · "
            f"Omitidas {results['skipped']} · Pendientes por contención {results['unavailable']}"
        )
