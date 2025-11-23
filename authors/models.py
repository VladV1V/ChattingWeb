import os
import uuid
from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver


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

    def clean(self):
        if self.url:
            self.url = self.url.strip()
            parsed = urlparse(self.url)
            if not parsed.scheme:
                self.url = f"https://{self.url}"

            if not self.url.endswith("/"):
                self.url += "/"

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def base_url(self):
        parsed = urlparse(self.url)
        return f"{parsed.scheme}://{parsed.netloc}"

    def to_compatible_json(self):
        return {
            "name": self.display_name,
            "base_url": self.base_url,  # Uses the stripped version
            "basic_auth_user": self.username,
            "basic_auth_password": self.password,
            "enabled": self.is_active
        }

    @classmethod
    def from_compatible_json(cls, data):
        incoming_url = data.get("base_url", "")
        if not incoming_url.endswith("/api/") and not incoming_url.endswith("/api"):
            incoming_url = incoming_url.rstrip("/") + "/api/"

        node, created = cls.objects.update_or_create(
            url=incoming_url,
            defaults={
                "display_name": data.get("name", "Unknown Node"),
                "username": data.get("basic_auth_user", ""),
                "password": data.get("basic_auth_password", ""),
                "is_active": data.get("enabled", True)
            }
        )
        return node

def _normalize_host(url):

    if not url:
        return ""
    return url.rstrip("/") + "/"


@receiver(post_delete, sender=RemoteNode)
def delete_authors_on_node_delete(sender, instance, **kwargs):

    target_host = _normalize_host(instance.url)
    # Delete authors belonging to this node
    Author.objects.filter(host=target_host).delete()


@receiver(pre_save, sender=RemoteNode)
def delete_authors_on_node_deactivation(sender, instance, **kwargs):

    # If this is a new node (no primary key yet), it can't be a deactivation
    if not instance.pk:
        return

    try:
        # Fetch the existing version from the DB to compare
        previous_node = RemoteNode.objects.get(pk=instance.pk)

        # If it was active, and the new version is inactive
        if previous_node.is_active and not instance.is_active:
            target_host = _normalize_host(instance.url)
            Author.objects.filter(host=target_host).delete()

    except RemoteNode.DoesNotExist:
        # Should not happen in pre_save for existing PK, but safe to ignore
        pass