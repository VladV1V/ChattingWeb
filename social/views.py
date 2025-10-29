from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseForbidden, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from authors.models import Author
from .models import Follow

from django.shortcuts import get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden, HttpResponseBadRequest, HttpResponseNotAllowed
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from authors.models import Author
from entries.models import Entry
from .models import Comment, Like
from django.utils import timezone
import uuid
from django.views.decorators.http import require_POST

from . import services as follow_svc

from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme


@login_required
def follow_request(request, author_id, target_id):
    """Send a follow request from author_id to target_id."""
    from_author = get_object_or_404(Author, id=author_id)
    to_author = get_object_or_404(Author, id=target_id)
    if from_author == to_author:
        return JsonResponse({'error': 'Cannot follow yourself.'}, status=400)
    # Only allow the logged-in user to send from their own author account
    if from_author.user != request.user:
        return HttpResponseForbidden("You can only use your own author account.")

    if follow(from_author, to_author):
        return JsonResponse({'message': 'Follow request sent.'})
    return JsonResponse({'message': 'Follow request failed.'}, status=400)

@login_required
def follow_requests_list(request, author_id):
    """View incoming follow requests for an author."""
    author = get_object_or_404(Author, id=author_id)
    if author.user != request.user:
        return HttpResponseForbidden("You can only view your own follow requests.")
    requests = Follow.objects.filter(to_author=author, status='pending')
    # You may want to render as HTML or JSON:
    return render(request, "social/follow_requests.html", {"requests": requests, "author": author})

@login_required
def approve_follow(request, author_id, request_id):
    """Approve a follow request."""
    author = get_object_or_404(Author, id=author_id)
    if author.user != request.user:
        return HttpResponseForbidden("You can only approve your own follow requests.")
    follow = get_object_or_404(Follow, id=request_id, to_author=author, status='pending')
    follow.status = 'approved'
    follow.save()
    return JsonResponse({'message': 'Follow request approved.'})

@login_required
def deny_follow(request, author_id, request_id):
    """Deny a follow request."""
    author = get_object_or_404(Author, id=author_id)
    if author.user != request.user:
        return HttpResponseForbidden("You can only deny your own follow requests.")
    follow = get_object_or_404(Follow, id=request_id, to_author=author, status='pending')
    follow.status = 'denied'
    follow.save()
    return JsonResponse({'message': 'Follow request denied.'})

@login_required
def unfollow(request, author_id, target_id):
    """Unfollow an author."""
    from_author = get_object_or_404(Author, id=author_id)
    to_author = get_object_or_404(Author, id=target_id)
    if from_author.user != request.user:
        return HttpResponseForbidden("You can only unfollow from your own author account.")
    Follow.objects.filter(from_author=from_author, to_author=to_author, status='approved').delete()
    return JsonResponse({'message': 'Unfollowed.'})

@require_POST
@login_required
def follow_toggle(request, target_id):
    me = request.user.author
    to_author = get_object_or_404(Author, id=target_id)
    if me == to_author:
        return HttpResponseForbidden("Cannot follow yourself.")

    following_now = follow_svc.follow_toggle(me, to_author)
    followers_count = follow_svc.follower_count(to_author, approved_only=True)

    # AJAX? return JSON
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "following": following_now, "followers_count": followers_count})

    # Non-AJAX: PRG redirect back safely, else to profile
    next_url = request.POST.get("next") or request.GET.get("next") or request.META.get("HTTP_REFERER")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("author_profile", author_id=to_author.id)


# --- Permissions, entry helpers (update as needed for friends-only/followers-only) ---

def get_entry_by_serial(author_serial, entry_serial):
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, id=entry_serial, author=author)
    return entry

def get_author_from_user(user):
    return get_object_or_404(Author, user=user)


def are_friends(author_a, author_b):
    """
    Returns True if author_a and author_b both follow each other (status='approved').
    """
    if not author_a or not author_b or author_a == author_b:
        return False
    follows_a_to_b = Follow.objects.filter(from_author=author_a, to_author=author_b, status='approved').exists()
    follows_b_to_a = Follow.objects.filter(from_author=author_b, to_author=author_a, status='approved').exists()
    return follows_a_to_b and follows_b_to_a

def is_admin(user):
    return user.is_staff

def can_view_entry(user, entry):
    # Deleted
    if entry.visibility == 'DELETED' or getattr(entry, 'is_deleted', False):
        # Only admins or entry author can see
        if not user.is_authenticated:
            return False
        if is_admin(user) or user == entry.author.user:
            return True
        return False
    # Public/unlisted
    if entry.visibility in ['PUBLIC', 'UNLISTED']:
        return True
    # Friends
    if entry.visibility == 'FRIENDS':
        if not user.is_authenticated:
            return False
        user_author = get_author_from_user(user)
        return are_friends(entry.author, user_author) or user == entry.author.user or is_admin(user)
    return False

def can_comment_on(user, entry):
    # Deleted
    if entry.visibility == 'DELETED' or getattr(entry, 'is_deleted', False):
        return False
    # Public/unlisted
    if entry.visibility in ['PUBLIC', 'UNLISTED']:
        return user.is_authenticated
    # Friends
    if entry.visibility == 'FRIENDS':
        if not user.is_authenticated:
            return False
        user_author = get_author_from_user(user)
        return are_friends(entry.author, user_author)
    return False

def can_like_entry(user, entry):
    # Deleted
    if entry.visibility == 'DELETED' or getattr(entry, 'is_deleted', False):
        return False
    # Public/unlisted
    if entry.visibility in ['PUBLIC', 'UNLISTED']:
        return user.is_authenticated
    # Friends
    if entry.visibility == 'FRIENDS':
        if not user.is_authenticated:
            return False
        user_author = get_author_from_user(user)
        return are_friends(entry.author, user_author)
    return False


# --- COMMENTS API: GET/POST for entries by serial, GET for FQID ---

# TODO: implement for remote in future parts
# TODO: add UI for this in entry webpage.

@login_required
@csrf_exempt
def list_entry_comments(request, author_serial, entry_serial):
    entry = get_entry_by_serial(author_serial, entry_serial)
    entry_fqid = request.build_absolute_uri(entry.get_absolute_url())
    if request.method == "GET":
        if not can_view_entry(request.user, entry):
            return HttpResponseForbidden("Not allowed to view comments for this entry.")
        comments = Comment.objects.filter(entry=entry_fqid).order_by("published")
        return JsonResponse({"comments": [
            {
                "id": c.id,
                "author": c.author_fqid,
                "comment": c.comment,
                "content_type": c.content_type,
                "published": c.published,
                "entry": c.entry,
            } for c in comments
        ]})
    elif request.method == "POST":
        if not can_comment_on(request.user, entry):
            return HttpResponseForbidden("Not allowed to comment on this entry.")
        # Try to parse as JSON, fallback to form POST (support both)
        text = request.POST.get("comment")
        if not text and request.body:
            import json
            try:
                data = json.loads(request.body)
                text = data.get("comment")
            except Exception:
                text = None
        text = (text or "").strip()
        if not text:
            return HttpResponseBadRequest("Comment cannot be empty.")
        author_obj = get_author_from_user(request.user)
        comment_uuid = uuid.uuid4()
        fqid = f"{request.build_absolute_uri('/')[:-1]}/comments/{comment_uuid}"
        comment = Comment.objects.create(
            id=fqid,
            author=author_obj,
            author_fqid=author_obj.url,
            comment=text,
            content_type="text/plain",
            published=timezone.now(),
            entry=entry_fqid,
        )
        return JsonResponse({
            "message": "Comment posted.",
            "comment": {
                "id": comment.id,
                "author": comment.author_fqid,
                "comment": comment.comment,
                "published": comment.published,
                "entry": comment.entry,
            }
        }, status=201)
    else:
        return HttpResponseNotAllowed(["GET", "POST"])

def list_entry_fqid_comments(request, entry_fqid):
    # This endpoint is open to federated/remote access
    comments = Comment.objects.filter(entry=entry_fqid).order_by("published")
    return JsonResponse({"comments": [
        {
            "id": c.id,
            "author": c.author_fqid,
            "comment": c.comment,
            "published": c.published,
            "entry": c.entry,
        } for c in comments
    ]})

# --- LIKES API: GET/POST for entries by serial, GET for FQID, GET for comments ---

# TODO: implement remote version in the future.
# TODO: add UI for this in entry webpage.

@login_required
@csrf_exempt
def list_entry_likes(request, author_serial, entry_serial):
    entry = get_entry_by_serial(author_serial, entry_serial)
    entry_fqid = request.build_absolute_uri(entry.get_absolute_url())
    if request.method == "GET":
        likes = Like.objects.filter(object=entry_fqid).order_by("published")
        return JsonResponse({"likes": [
            {
                "id": l.id,
                "author": l.author_fqid,
                "published": l.published,
                "object": l.object,
            } for l in likes
        ]})
    elif request.method == "POST":
        if not can_like_entry(request.user, entry):
            return HttpResponseForbidden("Not allowed to like this entry.")
        author_obj = get_author_from_user(request.user)
        # Prevent duplicate likes by this user on this object
        already_liked = Like.objects.filter(author=author_obj, object=entry_fqid).exists()
        if already_liked:
            return JsonResponse({"message": "Already liked."})
        like_uuid = uuid.uuid4()
        fqid = f"{request.build_absolute_uri('/')[:-1]}/likes/{like_uuid}"
        like = Like.objects.create(
            id=fqid,
            author=author_obj,
            author_fqid=author_obj.url,
            published=timezone.now(),
            object=entry_fqid,
        )
        return JsonResponse({"message": "Liked."}, status=201)
    else:
        return HttpResponseNotAllowed(["GET", "POST"])

def list_entry_fqid_likes(request, entry_fqid):
    likes = Like.objects.filter(object=entry_fqid).order_by("published")
    return JsonResponse({"likes": [
        {
            "id": l.id,
            "author": l.author_fqid,
            "published": l.published,
            "object": l.object,
        } for l in likes
    ]})

# TODO: test this

def list_comment_likes(request, comment_fqid):
    likes = Like.objects.filter(object=comment_fqid).order_by("published")
    return JsonResponse({"likes": [
        {
            "id": l.id,
            "author": l.author_fqid,
            "published": l.published,
            "object": l.object,
        } for l in likes
    ]})

# --- Inbox stub, required for federation but can be left as not implemented ---

# TODO: implement
@csrf_exempt
def author_inbox(request, author_serial):
    return JsonResponse({"message": "Not implemented."}, status=501)