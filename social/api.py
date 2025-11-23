"""
We used cursor to generate the code for the API views.
"""
from rest_framework.decorators import api_view
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiTypes

from social import services as svc
from .serializers import (
    CommentCreateSerializer,
    CommentSerializer,
    LikeSerializer,
    FollowSerializer,
)
from .models import Comment, Like, Follow
from authors.models import Author


@extend_schema(summary="Healthcheck", responses={200: dict})
@api_view(["GET"])
def ping(request):
    return Response({"ok": True})


@extend_schema(
    exclude=True,
    summary="Create a comment",
    tags=["Comments"],
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.STR, OpenApiParameter.PATH, description="Author UUID"),
        OpenApiParameter("entry_serial", OpenApiTypes.STR, OpenApiParameter.PATH, description="Entry UUID"),
    ],
    request=CommentCreateSerializer,
    responses={201: None, 403: None, 400: None},
)
@api_view(["POST"])
def api_create_entry_comment(request, author_serial, entry_serial):
    entry = svc.get_entry(author_serial, entry_serial)
    if not svc.can_comment_on(request.user, entry):
        return Response({"detail": "Not allowed to comment."}, status=403)

    data = request.data or {}
    text = str(data.get("comment", "")).strip()
    if not text:
        return Response({"detail": "Comment cannot be empty."}, status=400)

    me_author = svc.get_author_for_user(request.user)
    entry_fqid, _ = svc.entry_fqid_aliases(entry, request)
    svc.add_comment(request=request, me_author=me_author, entry_fqid=entry_fqid, text=text)
    return Response(status=201)


@extend_schema(
    summary="List comments for entry",
    tags=["Comments"],
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.STR, OpenApiParameter.PATH, description="Author UUID"),
        OpenApiParameter("entry_serial", OpenApiTypes.STR, OpenApiParameter.PATH, description="Entry UUID"),
    ],
    responses={200: CommentSerializer(many=True)},
)
@api_view(["GET"])
def api_list_entry_comments(request, author_serial, entry_serial):
    entry = svc.get_entry(author_serial, entry_serial)
    if not svc.can_view_entry(request.user, entry):
        return Response({"detail": "Not allowed."}, status=403)
    _, entry_aliases = svc.entry_fqid_aliases(entry, request)
    comments = Comment.objects.filter(entry__in=entry_aliases).order_by("published")
    data = [
        {
            "id": c.id,
            "author": c.author_fqid,
            "comment": c.comment,
            "content_type": c.content_type,
            "published": c.published,
            "entry": c.entry,
        }
        for c in comments
    ]
    return Response(data)


@extend_schema(
    summary="List likes for entry",
    tags=["Likes"],
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.STR, OpenApiParameter.PATH),
        OpenApiParameter("entry_serial", OpenApiTypes.STR, OpenApiParameter.PATH),
    ],
    responses={200: LikeSerializer(many=True)},
)
@api_view(["GET"])
def api_list_entry_likes(request, author_serial, entry_serial):
    entry = svc.get_entry(author_serial, entry_serial)
    _, entry_aliases = svc.entry_fqid_aliases(entry, request)
    likes = Like.objects.filter(object__in=entry_aliases).order_by("published")
    data = [
        {
            "id": l.id,
            "author": l.author_fqid,
            "author_fqid": l.author_fqid,
            "published": l.published,
            "object": l.object,
        }
        for l in likes
    ]
    return Response(data)


@extend_schema(
    exclude=True,
    summary="Create like for entry",
    tags=["Likes"],
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.STR, OpenApiParameter.PATH),
        OpenApiParameter("entry_serial", OpenApiTypes.STR, OpenApiParameter.PATH),
    ],
    responses={201: None, 200: None, 403: None},
)
@api_view(["POST"])
def api_create_entry_like(request, author_serial, entry_serial):
    entry = svc.get_entry(author_serial, entry_serial)
    if not svc.can_like_entry(request.user, entry):
        return Response({"detail": "Not allowed."}, status=403)
    me_author = svc.get_author_for_user(request.user)
    entry_fqid, _ = svc.entry_fqid_aliases(entry, request)
    created = svc.add_like(request=request, me_author=me_author, object_fqid=entry_fqid)
    return Response(status=201 if created else 200)


@extend_schema(
    summary="List likes for comment",
    tags=["Likes"],
    parameters=[OpenApiParameter("comment_fqid", OpenApiTypes.STR, OpenApiParameter.PATH)],
    responses={200: LikeSerializer(many=True)},
)
@api_view(["GET"])
def api_list_comment_likes(request, comment_fqid):
    base = str(comment_fqid).rstrip("/")
    aliases = [base, f"{base}/"]
    likes = Like.objects.filter(object__in=aliases).order_by("published")
    data = [
        {
            "id": l.id,
            "author": l.author_fqid,
            "author_fqid": l.author_fqid,
            "published": l.published,
            "object": l.object,
        }
        for l in likes
    ]
    return Response(data)


@extend_schema(
    exclude=True,
    summary="Create like for comment",
    tags=["Likes"],
    parameters=[OpenApiParameter("comment_fqid", OpenApiTypes.STR, OpenApiParameter.PATH)],
    responses={201: None, 200: None, 403: None},
)
@api_view(["POST"])
def api_create_comment_like(request, comment_fqid):
    comment = Comment.objects.filter(id=comment_fqid).first()
    if not comment:
        return Response({"detail": "Comment not found."}, status=404)
    me_author = svc.get_author_for_user(request.user)
    if comment.author_id == me_author.id:
        return Response({"detail": "Cannot like your own comment."}, status=403)
    created = svc.add_comment_like(request=request, me_author=me_author, comment_fqid=comment_fqid)
    return Response(status=201 if created else 200)


@extend_schema(
    exclude=True,
    summary="Send follow request",
    tags=["Follows"],
    parameters=[
        OpenApiParameter("author_id", OpenApiTypes.STR, OpenApiParameter.PATH),
        OpenApiParameter("target_id", OpenApiTypes.STR, OpenApiParameter.PATH),
    ],
    responses={200: dict, 400: dict, 403: dict},
)
@api_view(["POST"])
def api_follow_request(request, author_id, target_id):
    from_author = Author.objects.filter(id=author_id).first()
    to_author = Author.objects.filter(id=target_id).first()
    if not from_author or not to_author:
        return Response({"detail": "Author not found."}, status=404)
    if from_author.user != request.user:
        return Response({"detail": "You can only use your own author account."}, status=403)
    if from_author.id == to_author.id:
        return Response({"detail": "Cannot follow yourself."}, status=400)
    ok = svc.follow(from_author, to_author)
    return Response({"message": "Follow request sent." if ok else "Follow request failed."}, status=200 if ok else 400)


@extend_schema(
    exclude=True,
    summary="List pending follow requests for author",
    tags=["Follows"],
    parameters=[OpenApiParameter("author_id", OpenApiTypes.STR, OpenApiParameter.PATH)],
    responses={200: FollowSerializer(many=True), 403: dict},
)
@api_view(["GET"])
def api_follow_requests_list(request, author_id):
    author = Author.objects.filter(id=author_id).first()
    if not author:
        return Response({"detail": "Author not found."}, status=404)
    if author.user != request.user:
        return Response({"detail": "You can only view your own follow requests."}, status=403)
    reqs = Follow.objects.filter(to_author=author, status="pending").order_by("-created_at")
    data = [
        {
            "id": r.id,
            "from_author": r.from_author_id,
            "to_author": r.to_author_id,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in reqs
    ]
    return Response(data)


@extend_schema(
    exclude=True,
    summary="Approve a follow request",
    tags=["Follows"],
    parameters=[
        OpenApiParameter("author_id", OpenApiTypes.STR, OpenApiParameter.PATH),
        OpenApiParameter("request_id", OpenApiTypes.INT, OpenApiParameter.PATH),
    ],
    responses={200: dict, 403: dict, 404: dict},
)
@api_view(["POST"])
def api_approve_follow(request, author_id, request_id):
    author = Author.objects.filter(id=author_id).first()
    if not author:
        return Response({"detail": "Author not found."}, status=404)
    if author.user != request.user:
        return Response({"detail": "You can only approve your own follow requests."}, status=403)
    f = Follow.objects.filter(id=request_id, to_author=author, status="pending").first()
    if not f:
        return Response({"detail": "Request not found."}, status=404)
    f.status = "approved"
    f.save(update_fields=["status"])
    return Response({"message": "Follow request approved."})


@extend_schema(
    exclude=True,
    summary="Deny a follow request",
    tags=["Follows"],
    parameters=[
        OpenApiParameter("author_id", OpenApiTypes.STR, OpenApiParameter.PATH),
        OpenApiParameter("request_id", OpenApiTypes.INT, OpenApiParameter.PATH),
    ],
    responses={200: dict, 403: dict, 404: dict},
)
@api_view(["POST"])
def api_deny_follow(request, author_id, request_id):
    author = Author.objects.filter(id=author_id).first()
    if not author:
        return Response({"detail": "Author not found."}, status=404)
    if author.user != request.user:
        return Response({"detail": "You can only deny your own follow requests."}, status=403)
    f = Follow.objects.filter(id=request_id, to_author=author, status="pending").first()
    if not f:
        return Response({"detail": "Request not found."}, status=404)
    f.status = "denied"
    f.save(update_fields=["status"])
    return Response({"message": "Follow request denied."})


@extend_schema(
    exclude=True,
    summary="Toggle follow",
    tags=["Follows"],
    parameters=[OpenApiParameter("target_id", OpenApiTypes.STR, OpenApiParameter.PATH)],
    responses={200: dict, 403: dict},
)
@api_view(["POST"])
def api_follow_toggle(request, target_id):
    me = svc.get_author_for_user(request.user)
    to_author = Author.objects.filter(id=target_id).first()
    if not to_author:
        return Response({"detail": "Author not found."}, status=404)
    if me.id == to_author.id:
        return Response({"detail": "Cannot follow yourself."}, status=400)
    following_now = svc.follow_toggle(me, to_author)
    followers_count = svc.follower_count(to_author, approved_only=True)
    return Response({"ok": True, "following": following_now, "followers_count": followers_count})


