from django.conf import settings
from django.core.management.base import BaseCommand
from authors.models import Author


def _local_host():
    root = getattr(settings, "LOCAL_API_ROOT", "")
    root = (root or "").strip()
    if not root:
        return ""
    return root.rstrip("/") + "/"


class Command(BaseCommand):
    help = "Update local authors with LOCAL_API_ROOT host and URL"

    def handle(self, *args, **options):
        host = _local_host()
        if not host:
            self.stdout.write("LOCAL_API_ROOT is not configured.")
            return
        updated = 0
        base = host.rstrip("/")
        for author in Author.objects.exclude(user=None):
            desired_host = host
            desired_url = f"{base}/authors/{author.id}"
            if author.host != desired_host or author.url != desired_url:
                author.host = desired_host
                author.url = desired_url
                author.save(update_fields=["host", "url"])
                updated += 1
        self.stdout.write(f"Updated {updated} authors.")

