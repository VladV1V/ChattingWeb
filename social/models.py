from django.db import models

# TODO: implement APIs using current models

class Comment(models.Model):
    id = models.URLField(primary_key=True, max_length=512)
    author = models.ForeignKey("author.Author", on_delete=models.SET_NULL, null=True, blank=True, related_name="comments")
    author_fqid = models.URLField(max_length=512)
    comment = models.TextField()
    content_type = models.CharField(max_length=50, default="text/plain")
    published = models.DateTimeField()
    entry = models.URLField(db_index=True, max_length=512)

    def __str__(self):
        return self.id

class Like(models.Model):
    id = models.URLField(primary_key=True, max_length=512)
    author = models.ForeignKey("author.Author", on_delete=models.SET_NULL, null=True, blank=True, related_name="likes")
    author_fqid = models.URLField(max_length=512)
    published = models.DateTimeField()
    object = models.URLField(db_index=True, max_length=512)

    def __str__(self):
        return self.id
