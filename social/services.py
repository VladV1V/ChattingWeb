from uuid import uuid4
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.shortcuts import get_object_or_404
from requests.auth import HTTPBasicAuth
from authors.api_views import _get_or_create_remote_author

from authors.models import Author
from entries.models import Entry
from authors.utils import (
    send_to_remote_inbox,
    build_like_object,
    build_comment_object,
    build_follow_object,
    get_author_api_root,
    get_remote_node_for_url,
    get_author_serial,
)
from authors.api_views import store_entry_payload
from .models import Follow, Like, Comment

# Helpers


def _origin(request) -> str:
    # absolute site root, no trailing slash
    return request.build_absolute_uri('/').rstrip('/')


def _netloc(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    if not parsed.netloc:
        return ""
    return parsed.netloc.lower()


def _url_is_local(url: str) -> bool:
    target = _netloc(url)
    if not target:
        return False
    candidates = [
        _netloc(getattr(settings, "LOCAL_API_ROOT", "")),
        _netloc(getattr(settings, "BASE_URL", "")),
    ]
    return any(candidate and candidate == target for candidate in candidates)


def _fq(*, origin: str, path: str) -> str:
    # join origin with path like "likes/<uuid>"
    return f"{origin}/{path.lstrip('/')}"

def entry_fqid_aliases(entry, request=None):
    local_url = None
    if request is not None:
        local_url = request.build_absolute_uri(entry.get_absolute_url())
    canonical = getattr(entry, "fqid", None) or local_url
    aliases = []
    for value in (canonical, local_url):
        if value and value not in aliases:
            aliases.append(value)
    return canonical, aliases

def get_author_for_user(user):
    return get_object_or_404(Author, user=user)

def get_entry(author_serial, entry_serial):
    author = get_object_or_404(Author, id=author_serial)
    return get_object_or_404(Entry, id=entry_serial, author=author)

def can_view_entry_on_profile(user, entry):
    if getattr(entry, "is_deleted", False) or entry.visibility == "DELETED":
        return user.is_authenticated and (user.is_staff or user == entry.author.user)
    if entry.visibility == "PUBLIC":
        return True
    if entry.visibility == "UNLISTED":
        if not user.is_authenticated:
            return False
        me = getattr(user, "author", None)
        if me is None:
            return user == entry.author.user
        return (user == entry.author.user) or is_following(me, entry.author)
    #This code was revised using ChatGPT5, "how do I ensure the entry is visible to mutual followers and the author only?",Accessed 2-11-2025
    #The entry is visible to only the author or mutual followers:
    if entry.visibility == "FRIENDS":
        if not user.is_authenticated:
            return False
        #404 error is avoided if the viewer has no 'author' attribute 
        me = getattr(user, "author", None)
        if me is None:
            return user == entry.author.user
        return user == entry.author.user or is_friend(entry.author, me)
    return False

def can_view_entry(user, entry):
    if getattr(entry, "is_deleted", False) or entry.visibility == "DELETED":
        return user.is_authenticated and (user.is_staff or user == entry.author.user)
    if entry.visibility == "UNLISTED":
        return True
    if entry.visibility in ("PUBLIC"):
        return True
    #This code was revised using ChatGPT5, "how do I ensure the entry is visible to mutual followers and the author only?",Accessed 2-11-2025
    #The entry is visible to only the author or mutual followers:
    if entry.visibility == "FRIENDS":
        if not user.is_authenticated:
            return False
        #404 error is avoided if the viewer has no 'author' attribute 
        me = getattr(user, "author", None)
        if me is None:
            return getattr(user, "is_staff", False) or user == entry.author.user
        return getattr(user, "is_staff", False) or user == entry.author.user or is_friend(entry.author, me)
    return False

def can_comment_on(user, entry):
    if getattr(entry, "is_deleted", False) or entry.visibility == "DELETED":
        return False
    if entry.visibility in ("PUBLIC", "UNLISTED"):
        return user.is_authenticated
    if entry.visibility == "FRIENDS":
        if not user.is_authenticated:
            return False
        me = get_author_for_user(user)
        return user == entry.author.user or is_friend(entry.author, me)
    return False

def can_like_entry(user, entry):
    if getattr(entry, "is_deleted", False) or entry.visibility == "DELETED":
        return False
    if entry.visibility in ("PUBLIC", "UNLISTED"):
        return user.is_authenticated
    if entry.visibility == "FRIENDS":
        if not user.is_authenticated:
            return False
        me = get_author_for_user(user)
        return user == entry.author.user or is_friend(entry.author, me)
    return False


# Follow

def follow(from_author, to_author):
    if not from_author or not to_author or from_author == to_author:
        return False
    with transaction.atomic():
        follow_obj, created = Follow.objects.get_or_create(
            from_author=from_author, to_author=to_author,
            defaults={'status': 'pending'}
        )
    if _is_remote_author(to_author):
        if follow_obj.status != "approved":
            follow_obj.status = "approved"
            follow_obj.save(update_fields=["status"])
    if created and _is_remote_author(to_author):
        summary = f"{from_author.display_name} wants to follow {to_author.display_name}"
        payload = build_follow_object(follow_obj, summary)
        inbox_url = _inbox_for_author(to_author)
        if inbox_url:
            send_to_remote_inbox(inbox_url, payload)
    return True

def unfollow(from_author, to_author):
    if not from_author or not to_author or from_author == to_author:
        return False
    deleted, _ = Follow.objects.filter(
        from_author=from_author, to_author=to_author
    ).delete()
    return deleted > 0

def is_following(from_author, to_author):
    if not from_author or not to_author or from_author == to_author:
        return False
    return Follow.objects.filter(
        from_author=from_author, to_author=to_author, status="approved"
    ).exists()

def follow_toggle(from_author, to_author):
    if display_follow_for_viewer(from_author, to_author):
        unfollow(from_author, to_author)
        return False
    follow(from_author, to_author)
    return True

def display_follow_for_viewer(from_author, to_author):
    if not from_author or not to_author or from_author == to_author:
        return False
    return Follow.objects.filter(from_author=from_author, to_author=to_author).exists()

def follower_count(user, approved_only=True):
    qs = Follow.objects.filter(to_author=user)
    if approved_only:
        qs = qs.filter(status='approved')
    return qs.count()

def is_friend(a, b):
    return is_following(a, b) and is_following(b, a)

# Like

@transaction.atomic
def add_like(*, request, me_author, object_fqid) -> bool:
    """
    Idempotently create a Like for object_fqid (entry or comment) by me_author.
    """
    if Like.objects.filter(author=me_author, object=object_fqid).exists():
        return False
    like_id = _fq(origin=_origin(request), path=f"likes/{uuid4()}")
    like = Like.objects.create(
        id=like_id,
        author=me_author,
        author_fqid=me_author.url,
        published=timezone.now(),
        object=object_fqid,
    )
    _notify_like(like)
    return True

    
@transaction.atomic
def add_comment_like(*, request, me_author, comment_fqid) -> bool:
    """
    Idempotently create a Like for comment_fqid by me_author.
    Returns True if newly created, False if it already existed.
    """
    if Like.objects.filter(author=me_author, object=comment_fqid).exists():
        return False
    like_id = _fq(origin=_origin(request), path=f"likes/{uuid4()}")
    like = Like.objects.create(
        id=like_id,
        author=me_author,
        author_fqid=me_author.url,
        published=timezone.now(),
        object=comment_fqid,
    )
    _notify_like(like)
    return True

# Comment

@transaction.atomic
def add_comment(*, request, me_author, entry_fqid, text: str):
    """
    Create a Comment for entry_fqid by me_author with given text.
    """
    comment_id = _fq(origin=_origin(request), path=f"comments/{uuid4()}")
    comment = Comment.objects.create(
        id=comment_id,
        author=me_author,
        author_fqid=me_author.url,
        comment=text,
        content_type="text/plain",
        published=timezone.now(),
        entry=entry_fqid,
    )
    _notify_comment(comment)
    return True


def _notify_like(like):
    payload = build_like_object(like)

    inbox_urls = []
    primary_inbox = _inbox_for_object(like.object)
    if primary_inbox:
        inbox_urls.append(primary_inbox)

    comment_author_inbox = _remote_comment_author_inbox(like.object)
    if comment_author_inbox:
        inbox_urls.append(comment_author_inbox)

    if not inbox_urls:
        return

    sent_any = False
    seen = set()
    for inbox_url in inbox_urls:
        if not inbox_url or inbox_url in seen:
            continue
        seen.add(inbox_url)
        result = send_to_remote_inbox(inbox_url, payload)
        sent_any = sent_any or result
    

    _fan_out_like_to_followers(like, payload)



def _notify_comment(comment):
    inbox_url = _inbox_for_object(comment.entry)
    if not inbox_url:
        return
    payload = build_comment_object(comment)
    result = send_to_remote_inbox(inbox_url, payload)


def _is_remote_author(author):
    return author.user_id is None


def _inbox_for_author(author):
    api_root = get_author_api_root(author)
    if not api_root:
        return None
    serial = get_author_serial(author)
    return f"{api_root}/authors/{serial}/inbox/"


def _inbox_for_object(object_fqid):
    if not object_fqid or not object_fqid.startswith("http"):
        return None
    local_root = getattr(settings, "LOCAL_API_ROOT", "").rstrip("/")
    if local_root and object_fqid.startswith(local_root):
        pass
    
    if "/comments/" in object_fqid:
        comment = Comment.objects.filter(id=object_fqid).first()
        if comment and comment.entry:
                entry_parts = comment.entry.split("/authors/", 1)
                if len(entry_parts) == 2:
                    base = entry_parts[0]
                    author_fragment = entry_parts[1].split("/")[0]
                    return f"{base}/authors/{author_fragment}/inbox/"
                
    parts = object_fqid.split("/authors/", 1)
    if len(parts) != 2:
        return None
    author_fragment = parts[1].split("/")[0]
    base = parts[0]
    return f"{base}/authors/{author_fragment}/inbox/"


def _remote_comment_author_inbox(comment_fqid):
    if not comment_fqid:
        return None
    comment = (
        Comment.objects.select_related("author")
        .filter(id=comment_fqid)
        .first()
    )
    if not comment or not comment.author or not _is_remote_author(comment.author):
        return None
    return _inbox_for_author(comment.author)


def _author_from_entry_fqid(entry_fqid):
    if not entry_fqid:
        return None
    entry = Entry.objects.filter(fqid=entry_fqid).select_related("author").first()
    if entry and entry.author:
        return entry.author
    if "/authors/" not in entry_fqid:
        return None
    base, rest = entry_fqid.split("/authors/", 1)
    author_fragment = rest.split("/", 1)[0]
    author_url = f"{base}/authors/{author_fragment}"
    return Author.objects.filter(url=author_url).first()


def _entry_author_for_object(object_fqid):
    if not object_fqid:
        return None
    entry = Entry.objects.filter(fqid=object_fqid).select_related("author").first()
    if entry and entry.author:
        return entry.author
    author = _author_from_entry_fqid(object_fqid)
    if author:
        return author
    if "/comments/" in object_fqid:
        comment = Comment.objects.filter(id=object_fqid).first()
        if comment and comment.entry:
            entry = Entry.objects.filter(fqid=comment.entry).select_related("author").first()
            if entry and entry.author:
                return entry.author
            return _author_from_entry_fqid(comment.entry)
    return None


def _remote_follower_inboxes(object_fqid):
    author = _entry_author_for_object(object_fqid)
    if not author:
        return []
    qs = (
        Follow.objects.filter(to_author=author, status__in=["approved", "pending"])
        .select_related("from_author")
    )
    inboxes = []
    for relation in qs:
        follower = relation.from_author
        if not follower or not _is_remote_author(follower):
            continue
        if relation.status == "pending" and not is_following(author, follower):
            continue
        inbox = _inbox_for_author(follower)
        if inbox:
            inboxes.append(inbox)
    return inboxes



def _fan_out_like_to_followers(like, payload=None):
    if not like:
        return
    inboxes = _remote_follower_inboxes(like.object)
    if not inboxes:
        return
    payload = payload or build_like_object(like)
    seen = set()
    for inbox_url in inboxes:
        if not inbox_url or inbox_url in seen:
            continue
        seen.add(inbox_url)
        send_to_remote_inbox(inbox_url, payload)