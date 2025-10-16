import uuid
from django.db import models
from django.urls import reverse
from .constants import PUBLIC, DELETED, VISIBILITY_CHOICES, DEFAULT_CONTENT_TYPE

class Entry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey("authors.Author", on_delete=models.CASCADE, related_name="entries")
    title = models.CharField(max_length=140)
    content_type = models.CharField(max_length=50, default=DEFAULT_CONTENT_TYPE)  # P1: "text/plain"
    content = models.TextField()
    visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    is_deleted = models.BooleanField(default=False)
    published_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title} — {self.author}"

    def get_absolute_url(self):
        # Works whether Author has 'serial' or not.
        author_serial = getattr(self.author, "serial", self.author.pk)
        return reverse("entries:detail", args=[author_serial, str(self.id)])
