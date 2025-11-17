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
        _pull_remote_entries(to_author)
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
        print(f"[NOTIFY_LIKE] No inbox URL for object: {like.object}")
        return

    sent_any = False
    seen = set()
    for inbox_url in inbox_urls:
        if not inbox_url or inbox_url in seen:
            continue
        seen.add(inbox_url)
        print(f"[NOTIFY_LIKE] Sending to {inbox_url}")
        result = send_to_remote_inbox(inbox_url, payload)
        sent_any = sent_any or result
        print(f"[NOTIFY_LIKE] Result: {result}")

<<<<<<< HEAD
    _fan_out_like_to_followers(like, payload)

=======
    if not sent_any:
        print(f"[NOTIFY_LIKE] Failed to notify any inbox for object: {like.object}")
>>>>>>> parent of f3ea98f (implemented citations as well as adjusted tests for entries and social)


def _notify_comment(comment):
    inbox_url = _inbox_for_object(comment.entry)
    if not inbox_url:
        print(f"[NOTIFY_COMMENT] No inbox URL for entry: {comment.entry}")
        return
    payload = build_comment_object(comment)
    print(f"[NOTIFY_COMMENT] Sending to {inbox_url}")
    result = send_to_remote_inbox(inbox_url, payload)
    print(f"[NOTIFY_COMMENT] Result: {result}")


def _is_remote_author(author):
    return author.user_id is None


def _inbox_for_author(author):
    api_root = get_author_api_root(author)
    if not api_root:
        return None
    serial = get_author_serial(author)
    return f"{api_root}/authors/{serial}/inbox"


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
                    return f"{base}/authors/{author_fragment}/inbox"
                
    parts = object_fqid.split("/authors/", 1)
    if len(parts) != 2:
        return None
    author_fragment = parts[1].split("/")[0]
    base = parts[0]
    return f"{base}/authors/{author_fragment}/inbox"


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
        Follow.objects.filter(to_author=author, status="approved")
        .select_related("from_author")
    )
    inboxes = []
    for relation in qs:
        follower = relation.from_author
        if not follower or not _is_remote_author(follower):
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


def sync_remote_author_entries(author):
    if not author or not _is_remote_author(author):
        return
    _pull_remote_entries(author)


def _pull_remote_entries(author):
    api_root = get_author_api_root(author)
    if not api_root:
        print("❌ No API root found, cannot pull entries")
        return
    node = get_remote_node_for_url(api_root)
    print(f"🔍 Remote node: {node}")
    if not node:
        print("❌ No remote node found for this API root")
        return
    serial = get_author_serial(author)
    url = f"{api_root}/authors/{serial}/entries"
    print(f"🔍 Fetching entries from: {url}")
    try:
        response = requests.get(
            url,
            auth=HTTPBasicAuth(node.username, node.password),
            headers={"Accept": "application/json"},
            timeout=10,
        )
    except requests.RequestException:
        return
    if response.status_code != 200:
        return
    try:
        data = response.json()
    except ValueError:
        return
    entries = _extract_entries(data)
    for item in entries:
        if isinstance(item, dict):
            if "author" in item:
                _get_or_create_remote_author(item["author"])
        entry = store_entry_payload(item)
        # Pull likes and comments for each entry
        if entry and node:
            _pull_remote_likes(entry, node)
            _pull_remote_comments(entry, node)


def refresh_remote_interactions(entry):
    if not entry or not getattr(entry, "fqid", None):
        return
    node = get_remote_node_for_url(entry.fqid)
    if not node:
        return
    _pull_remote_likes(entry, node)
    _pull_remote_comments(entry, node)


def _extract_entries(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "entries", "results", "src", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


def _extract_items(data):
    """Extract items from paginated or list responses."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "src", "data", "results", "likes", "comments"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


def _remove_duplicate_likes(author, object_fqid, keep_like_id):
    if not author or not object_fqid:
        return
    qs = Like.objects.filter(author=author, object=object_fqid)
    if keep_like_id:
        qs = qs.exclude(id=keep_like_id)
    if qs.exists():
        qs.delete()


def _save_remote_like(like_data, object_fqid):
    if not object_fqid or not isinstance(like_data, dict):
        return
    author_data = like_data.get("author") or like_data.get("actor")
    if not author_data:
        return
    try:
        remote_author = _get_or_create_remote_author(author_data)
    except Exception:
        return
    like_id = like_data.get("id") or like_data.get("url")
    if not like_id:
        return
    published_str = like_data.get("published") or like_data.get("updated")
    published_dt = parse_datetime(published_str) if published_str else timezone.now()
    _remove_duplicate_likes(remote_author, object_fqid, like_id)
    Like.objects.update_or_create(
        id=like_id,
        defaults={
            "author": remote_author,
            "author_fqid": author_data.get("id", author_data.get("url", "")),
            "published": published_dt,
            "object": object_fqid,
        },
    )


def _pull_remote_likes(entry, node):
    if not entry.fqid:
        return
    
    likes_url = f"{entry.fqid}/likes"
    try:
        response = requests.get(
            likes_url,
            auth=HTTPBasicAuth(node.username, node.password),
            headers={"Accept": "application/json"},
            timeout=10,
        )
    except requests.RequestException:
        return
    
    if response.status_code != 200:
        return
    
    try:
        data = response.json()
    except ValueError:
        return
    
    likes = _extract_items(data)
    for like_data in likes:
        if not isinstance(like_data, dict):
            continue
        
        _save_remote_like(like_data, entry.fqid)


def _pull_remote_comments(entry, node):
    """Fetch and store comments for a remote entry."""
    if not entry.fqid:
        return

    comments_url = f"{entry.fqid}/comments"
    try:
        response = requests.get(
            comments_url,
            auth=HTTPBasicAuth(node.username, node.password),
            headers={"Accept": "application/json"},
            timeout=10,
        )
    except requests.RequestException:
        return
    
    if response.status_code != 200:
        return
    
    try:
        data = response.json()
    except ValueError:
        return
    
    comments = _extract_items(data)
    for comment_data in comments:
        if not isinstance(comment_data, dict):
            continue
        
        author_data = comment_data.get("author") or comment_data.get("actor")
        if not author_data:
            continue
        
        try:
            remote_author = _get_or_create_remote_author(author_data)
        except Exception:
            continue
        
        comment_id = comment_data.get("id")
        if not comment_id:
            continue
        
        from django.utils.dateparse import parse_datetime
        published_str = comment_data.get("published")
        published_dt = parse_datetime(published_str) if published_str else timezone.now()

        comment, _ = Comment.objects.update_or_create(
            id=comment_id,
            defaults={
                "author": remote_author,
                "author_fqid": author_data.get("id", author_data.get("url", "")),
                "comment": comment_data.get("comment", ""),
                "content_type": comment_data.get("contentType", "text/plain"),
                "published": published_dt,
                "entry": entry.fqid,
            },
        )

        likes_url = None
        likes_field = comment_data.get("likes") or comment_data.get("like")
        if isinstance(likes_field, str):
            likes_url = likes_field
        elif isinstance(likes_field, dict):
            likes_url = likes_field.get("id") or likes_field.get("url")
        elif isinstance(likes_field, list):
            for like_data in likes_field:
                _save_remote_like(like_data, comment_id)

        if likes_url:
            comment_like_alias, _ = entry_fqid_aliases(entry)
            Like.objects.filter(object=comment_id, author_fqid__startswith=likes_url).delete()
            _pull_remote_comment_likes(comment_id, node, likes_url)
        else:
            _pull_remote_comment_likes(comment_id, node, comment_id)


def _pull_remote_comment_likes(comment_fqid, node, likes_source):
    if not comment_fqid:
        return

    likes_url = likes_source or ""
    if not likes_url.endswith("/likes"):
        likes_url = f"{likes_url.rstrip('/')}/likes"

    if not likes_url.startswith("http"):
        return

    if _url_is_local(likes_url):
        print(f"[COMMENT_LIKES] Skipping local likes endpoint: {likes_url}")
        return

    like_node = get_remote_node_for_url(likes_url)
    if not like_node and node:
        fallback_prefix = (node.url or "").rstrip("/")
        if fallback_prefix and likes_url.startswith(fallback_prefix):
            like_node = node
    if not like_node:
        print(f"[COMMENT_LIKES] No remote node for likes URL: {likes_url}")
        return

    try:
        response = requests.get(
            likes_url,
            auth=HTTPBasicAuth(like_node.username, like_node.password) if like_node else None,
            headers={"Accept": "application/json"},
            timeout=10,
        )
    except requests.RequestException:
        return

    if response.status_code != 200:
        return

    try:
        data = response.json()
    except ValueError:
        return

    likes = _extract_items(data)
    for like_data in likes:
        if not isinstance(like_data, dict):
            continue

        _save_remote_like(like_data, comment_fqid)
