from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_slug
from django.db import transaction

from blog.agent_access import (
    MAX_CREDENTIAL_HOURS,
    AgentAccessDenied,
    issue_staging_credential,
    revoke_staging_credentials,
    staging_audience,
)
from blog.models import EditorialAgent, EditorialAgentCredential


class Command(BaseCommand):
    help = "Issue or revoke a draft-only bearer credential for the editorial agent."

    def add_arguments(self, parser):
        subcommands = parser.add_subparsers(dest="action", required=True)
        issue = subcommands.add_parser("issue")
        issue.add_argument("label")
        issue.add_argument("--author-id", type=int, required=True)
        lifetime = issue.add_mutually_exclusive_group()
        lifetime.add_argument("--ttl-hours", type=int, default=24)
        lifetime.add_argument("--no-expiry", action="store_true", help="Issue a key that is valid until revoked.")
        revoke = subcommands.add_parser("revoke")
        revoke.add_argument("credential_id", type=UUID)

    def handle(self, *args, **options):
        try:
            audience = staging_audience()
        except AgentAccessDenied as error:
            raise CommandError("The editorial agent is disabled in this environment.") from error

        if options["action"] == "issue":
            ttl_hours = None if options["no_expiry"] else options["ttl_hours"]
            credential, token = self.issue(options["label"], options["author_id"], ttl_hours)
            expires = credential.expires_at.isoformat() if credential.expires_at else "never"
            self.stderr.write(f"Credential ID: {credential.pk} (expires {expires})")
            self.stdout.write(token)
            return

        credentials = EditorialAgentCredential.objects.filter(pk=options["credential_id"], audience=audience)
        updated = revoke_staging_credentials(credentials)
        if not updated and not credentials.exists():
            raise CommandError("Credential not found in this staging audience.")
        self.stdout.write("Credential revoked.")

    @transaction.atomic
    def issue(self, label, author_id, ttl_hours):
        try:
            validate_slug(label)
        except ValidationError as error:
            raise CommandError("Use a valid agent label.") from error
        if len(label) > 100 or (ttl_hours is not None and not 1 <= ttl_hours <= MAX_CREDENTIAL_HOURS):
            raise CommandError(f"Use a label of up to 100 characters and a lifetime of 1–{MAX_CREDENTIAL_HOURS} hours.")
        author = get_user_model().objects.filter(pk=author_id, is_active=True).first()
        if author is None:
            raise CommandError("Select an existing active human author.")
        agent, _ = EditorialAgent.objects.get_or_create(label=label, defaults={"author": author})
        if agent.author_id != author.pk:
            raise CommandError("This agent already has a different responsible author.")
        try:
            return issue_staging_credential(agent, ttl_hours)
        except AgentAccessDenied as error:
            raise CommandError("The selected agent or author is inactive.") from error
