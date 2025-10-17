from django.db import models


# TODO: implement APIs using current models
class Comment(models.Model):
    id = models.URLField(primary_key=True)
    author = models.URLField()
    entry = models.URLField(db_index=True)
    content = models.TextField()
    commented_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Comment by {self.author} on {self.entry}"


class Like(models.Model):
    id = models.URLField(primary_key=True)
    author = models.URLField()
    entry = models.URLField(db_index=True)
    liked_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Liked by {self.author} on {self.entry}"

