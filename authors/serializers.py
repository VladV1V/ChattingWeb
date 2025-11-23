from rest_framework import serializers


'''The following fix for default profile image is revised from: Open AI ChatGPT5, https://chatgpt.com/, "default profile image fix", 23-Nov-2025'''
'''Comments are modified from VSCode Copilot suggestions.'''
# The default profile image URL to use if none is provided:
default_profile_img = "/static/authors/images/profile_img.png"

class RemoteAuthorSerializer(serializers.Serializer):
    type = serializers.CharField()
    id = serializers.CharField()
    displayName = serializers.CharField()
    host = serializers.CharField()
    url = serializers.CharField()
    github = serializers.CharField(allow_blank=True, required=False)
    profileImage = serializers.CharField(allow_blank=True, required=False)
    bio = serializers.CharField(allow_blank=True, required=False)

    # Override to_representation to set default profile image if none is provided
    def to_representation(self, instance):
        # Get the original representation
        data = super().to_representation(instance)

        # Check if profileImage is missing or empty, and set default if so
        profile = data.get("profileImage", None)
        if not profile:  
            data["profileImage"] = default_profile_img

        return data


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