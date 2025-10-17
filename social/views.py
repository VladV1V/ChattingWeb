from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import ListAPIView, CreateAPIView
from .models import Comment, Like
from .serializers import CommentSerializer, LikeSerializer

class AuthorInboxView(APIView):
    def post(self, request, author_serial):
        # Accept a federated Comment or Like (as JSON)
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

class EntryCommentsView(ListAPIView, CreateAPIView):
    serializer_class = CommentSerializer

    def get_queryset(self):
        # Return all comments on the given entry (by author_serial, entry_serial)
        return Comment.objects.none()

    def post(self, request, author_serial, entry_serial):
        # Create or federate a new comment
        return Response(status=status.HTTP_501_NOT_IMPLEMENTED)

class EntryFQIDCommentsView(ListAPIView):
    serializer_class = CommentSerializer

    def get_queryset(self):
        # Return all comments for entry with given FQID
        return Comment.objects.none()

class EntryLikesView(ListAPIView):
    serializer_class = LikeSerializer

    def get_queryset(self):
        # Return all likes for this entry (by author_serial, entry_serial)
        return Like.objects.none()

class EntryFQIDLikesView(ListAPIView):
    serializer_class = LikeSerializer

    def get_queryset(self):
        # Return all likes for entry with given FQID
        return Like.objects.none()

class CommentLikesView(ListAPIView):
    serializer_class = LikeSerializer

    def get_queryset(self):
        # Return all likes for the comment with given comment_fqid
        return Like.objects.none()
