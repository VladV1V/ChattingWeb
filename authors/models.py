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

    def __str__(self):
        return self.displayName