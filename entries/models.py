# entries/models.py
import uuid
from urllib.parse import urlparse
from django.db import models
from django.urls import reverse
from .constants import (
    PUBLIC,
    DELETED,
    VISIBILITY_CHOICES,
    DEFAULT_CONTENT_TYPE,
)


def _last_segment_from_fqid(fqid: str) -> str:
    """
    Given an author FQID like: https://node/api/authors/<serial>[/]
    return '<serial>'.
    """
    path = urlparse(fqid).path.rstrip("/")
    return path.split("/")[-1]


class Entry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(
        "authors.Author",
        on_delete=models.CASCADE,
        related_name="entries",
    )
    title = models.CharField(max_length=140)
    content_type = models.CharField(
        max_length=50,
        default=DEFAULT_CONTENT_TYPE,  
    )
    content = models.TextField()
    visibility = models.CharField(
        max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC
    )
    is_deleted = models.BooleanField(default=False)
    published_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title} — {self.author}"

    def get_absolute_url(self):
        """
        Build /authors/<author_serial>/entries/<uuid> from the author's FQID.
        Works even if Author has no 'serial' field.
        """
        author_serial = getattr(self.author, "serial", None)
        if not author_serial:
            author_serial = _last_segment_from_fqid(self.author.id)
        return reverse("entries:detail", args=[author_serial, str(self.id)])
