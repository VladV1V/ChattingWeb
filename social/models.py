from django.db import models
from authors.models import Author
from entries.constants import VISIBILITY_CHOICES

# TODO: implement APIs using current models

class Comment(models.Model):
    id = models.URLField(primary_key=True, max_length=512)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name='comments')
    author_fqid = models.URLField(max_length=512)
    comment = models.TextField()
    content_type = models.CharField(max_length=50, default="text/plain")
    published = models.DateTimeField()
    entry = models.URLField(db_index=True, max_length=512)

    def __str__(self):
        return self.id

class Like(models.Model):
    id = models.URLField(primary_key=True, max_length=512)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name='likes')
    author_fqid = models.URLField(max_length=512)
    published = models.DateTimeField()
    object = models.URLField(db_index=True, max_length=512)

    def __str__(self):
        return self.id

class Follow(models.Model):
    from_author = models.ForeignKey(Author, related_name="following", on_delete=models.CASCADE)
    to_author = models.ForeignKey(Author, related_name="followers", on_delete=models.CASCADE)
    status = models.CharField(
        max_length=20,
        choices=[('pending', 'Pending'), ('approved', 'Approved'), ('denied', 'Denied')],
        default='pending',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('from_author', 'to_author')


class EntryDelivery(models.Model):
    entry = models.ForeignKey("entries.Entry", on_delete=models.CASCADE, related_name="deliveries")
    recipient = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="delivered_entries")
    last_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES)
    last_sent_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("entry", "recipient")