from django.core.management.base import BaseCommand, CommandError
from authors.models import Author
from social.services import _pull_remote_entries


class Command(BaseCommand):
    help = "Pull remote entries for a specific author ID"

    def add_arguments(self, parser):
        parser.add_argument("author_id", help="UUID of remote author to sync")

    def handle(self, author_id, *args, **options):
        try:
            author = Author.objects.get(id=author_id, user=None)
        except Author.DoesNotExist:
            raise CommandError("Remote author not found.")
        _pull_remote_entries(author)
        self.stdout.write(f"Synchronized entries for {author_id}.")

