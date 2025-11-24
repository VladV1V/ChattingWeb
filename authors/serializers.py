from rest_framework import serializers


class RemoteAuthorSerializer(serializers.Serializer):
    type = serializers.CharField()
    id = serializers.CharField()
    displayName = serializers.CharField()
    host = serializers.CharField()
    url = serializers.CharField()
    github = serializers.CharField(allow_blank=True, required=False)
    profileImage = serializers.CharField(allow_blank=True, required=False)
    bio = serializers.CharField(allow_blank=True, required=False)
    label = serializers.CharField(default="Remote")


class RemoteCommentSerializer(serializers.Serializer):
    type = serializers.CharField()
    id = serializers.CharField()
    comment = serializers.CharField()
    contentType = serializers.CharField()
    published = serializers.DateTimeField()
    object = serializers.CharField()
    entry = serializers.CharField()
    author = RemoteAuthorSerializer()


class RemoteCommentCollectionSerializer(serializers.Serializer):
    type = serializers.CharField()
    items = RemoteCommentSerializer(many=True)
    comments = RemoteCommentSerializer(many=True)
    count = serializers.IntegerField()


class RemoteLikeSerializer(serializers.Serializer):
    type = serializers.CharField()
    id = serializers.CharField()
    object = serializers.CharField()
    published = serializers.DateTimeField()
    author = RemoteAuthorSerializer()


class RemoteLikeCollectionSerializer(serializers.Serializer):
    type = serializers.CharField()
    items = RemoteLikeSerializer(many=True)
    count = serializers.IntegerField()


class RemoteImageSerializer(serializers.Serializer):
    type = serializers.CharField()
    url = serializers.CharField()


class RemotePostSerializer(serializers.Serializer):
    type = serializers.CharField()
    id = serializers.CharField()
    title = serializers.CharField()
    content = serializers.CharField()
    contentType = serializers.CharField()
    visibility = serializers.CharField()
    published = serializers.DateTimeField()
    updated = serializers.DateTimeField()
    author = RemoteAuthorSerializer()
    source = serializers.CharField()
    origin = serializers.CharField()
    summary = serializers.CharField()
    description = serializers.CharField()
    image = RemoteImageSerializer(required=False, allow_null=True)


class RemotePostCollectionSerializer(serializers.Serializer):
    type = serializers.CharField()
    items = RemotePostSerializer(many=True)


class RemoteAuthorCollectionSerializer(serializers.Serializer):
    type = serializers.CharField()
    authors = RemoteAuthorSerializer(many=True)