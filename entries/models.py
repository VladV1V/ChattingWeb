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
    image = models.ImageField(upload_to="images/", blank=True, null=True)
    remote_image_url = models.URLField(blank=True, default="")
    fqid = models.URLField(unique=True, blank=True)
    source = models.URLField(blank=True)
    origin = models.URLField(blank=True)
    summary = models.CharField(max_length=256, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title} — {self.author}"

    def get_absolute_url(self):
        return reverse("entries:detail", args=[str(self.author.id), str(self.id)])

    def save(self, *args, **kwargs):
        host = self.author.host.rstrip("/") if getattr(self.author, "host", None) else ""
        if not self.fqid and host:
            self.fqid = f"{host}/api/authors/{self.author.id}/posts/{self.id or uuid.uuid4()}"
        if self.fqid:
            if not self.source:
                self.source = self.fqid
            if not self.origin:
                self.origin = self.fqid
        if not self.summary:
            self.summary = (self.title or "")[:250]
        if not self.description:
            self.description = self.summary
        if self.image and self.remote_image_url:
            self.remote_image_url = ""
        super().save(*args, **kwargs)

    @property
    def image_href(self):
        if self.image:
            try:
                return self.image.url
            except ValueError:
                return ""
        return self.remote_image_url or ""



