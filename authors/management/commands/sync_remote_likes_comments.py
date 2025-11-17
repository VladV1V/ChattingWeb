from django.core.management.base import BaseCommand
from entries.models import Entry
from authors.models import RemoteNode
from authors.utils import get_remote_node_for_url
from social.services import _pull_remote_likes, _pull_remote_comments


class Command(BaseCommand):
    help = "Sync likes and comments for all remote entries"

    def add_arguments(self, parser):
        parser.add_argument(
            "--entry-id",
            type=str,
            help="Sync a specific entry by ID (optional)",
        )

    def handle(self, *args, **options):
        entry_id = options.get("entry_id")
        
        if entry_id:
            try:
                entry = Entry.objects.get(id=entry_id)
            except Entry.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"Entry {entry_id} not found"))
                return
            
            if not entry.fqid:
                self.stdout.write(self.style.ERROR(f"Entry {entry_id} has no FQID (not remote)"))
                return
            
            node = get_remote_node_for_url(entry.fqid)
            if not node:
                self.stdout.write(self.style.ERROR(f"No remote node configured for {entry.fqid}"))
                return
            
            self.stdout.write(f"Syncing likes/comments for entry {entry_id}...")
            _pull_remote_likes(entry, node)
            _pull_remote_comments(entry, node)
            self.stdout.write(self.style.SUCCESS(f"Synced entry {entry_id}"))
        else:
            remote_entries = Entry.objects.exclude(fqid="").exclude(fqid__isnull=True)
            count = 0
            for entry in remote_entries:
                node = get_remote_node_for_url(entry.fqid)
                if node:
                    self.stdout.write(f"Syncing {entry.fqid}...")
                    _pull_remote_likes(entry, node)
                    _pull_remote_comments(entry, node)
                    count += 1
            
            self.stdout.write(self.style.SUCCESS(f"Synced {count} remote entries"))

