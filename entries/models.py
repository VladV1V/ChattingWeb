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
    source_id = models.CharField(max_length=64, null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title} — {self.author}"

    def get_absolute_url(self):
        return reverse("entries:detail", args=[str(self.author.id), str(self.id)])




class Like(models.Model):
    """
    A 'like' from an Author on an Entry.
    Enforces one like per (author, entry).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="likes")
    author = models.ForeignKey(
        "authors.Author",
        on_delete=models.CASCADE,
        related_name="entry_likes",          # was "likes"
        related_query_name="entry_like",     # disambiguates ORM filters too
    )