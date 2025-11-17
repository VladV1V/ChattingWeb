import uuid
from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
import os


def _local_api_host():
    root = getattr(settings, "LOCAL_API_ROOT", "")
    root = (root or "").strip()
    if not root:
        return ""
    return root.rstrip("/") + "/"

class Author(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    host = models.URLField(default=settings.BASE_URL + "/")
    url = models.URLField(unique=True, blank=True)
    display_name = models.CharField(max_length=100)
    github = models.URLField(blank=True, null=True)
    profile_image = models.URLField(blank=True, null=True)
    bio = models.TextField(blank=True)
    is_approved = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if "DYNO" in os.environ and self.user_id:
            self.host = settings.BASE_URL.rstrip("/") + "/"
        else:
            if self.user_id:
                local_host = _local_api_host()
                if local_host:
                    self.host = local_host
        if self.host:
            base = self.host.rstrip("/")
            if self.user_id or not self.url:
                self.url = f"{base}/authors/{self.id}"

        if not self.display_name:
            self.display_name = self.user.username if self.user else "Unknown"

        super().save(*args, **kwargs)




class RemoteNode(models.Model):
    url = models.URLField(unique=True)
    username = models.CharField(max_length=100)
    password = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    display_name = models.CharField(max_length=200)