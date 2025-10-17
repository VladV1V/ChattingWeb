from django.contrib.auth.models import User
from django.db import models

# Create your models here.
class Author(models.Model): # TODO: make it match api object structure completely
    # FQID: e.g., https://your-node.herokuapp.com/api/authors/abc123/
    id = models.URLField(primary_key=True, max_length=512)

    # Host URL of the node (e.g., https://your-node.herokuapp.com/api/)
    host = models.URLField(max_length=255)

    # Display name (required)
    displayName = models.CharField(max_length=255)

    # Optional: GitHub URL
    github = models.URLField(max_length=255, blank=True, null=True)

    profileImage = models.URLField(default="https://cdn.vectorstock.com/i/500p/28/66/gray-profile-silhouette-avatar-vector-21542866.jpg")

    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return self.displayName


class Entry(models.Model):
    id = models.URLField(primary_key=True)
    entry = models.URLField()


class Comment(models.Model):
    id = models.URLField(primary_key=True)
    entry = models.URLField()
    content = models.TextField()


class Like(models.Model):
    id = models.URLField(primary_key=True)
    entry = models.URLField()
    liked_by = models.URLField()
    liked_at = models.DateTimeField(auto_now_add=True)

    # Added for debugging purpose
    def __str__(self):
        return self.id