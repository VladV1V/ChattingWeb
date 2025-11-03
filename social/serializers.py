"""
We used cursor to generate code and help us implement swagger. (Help resolve issues with swagger).
"""

from rest_framework import serializers


class CommentCreateSerializer(serializers.Serializer):
    comment = serializers.CharField()


class CommentSerializer(serializers.Serializer):
    id = serializers.CharField()
    author = serializers.CharField()
    comment = serializers.CharField()
    content_type = serializers.CharField()
    published = serializers.DateTimeField()
    entry = serializers.CharField()


class LikeSerializer(serializers.Serializer):
    id = serializers.CharField()
    author = serializers.CharField()
    author_fqid = serializers.CharField()
    published = serializers.DateTimeField()
    object = serializers.CharField()


class FollowSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    from_author = serializers.UUIDField()
    to_author = serializers.UUIDField()
    status = serializers.CharField()
    created_at = serializers.DateTimeField()


