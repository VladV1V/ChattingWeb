from uuid import uuid4
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404

from authors.models import Author
from entries.models import Entry
from .models import Follow, Like, Comment

# Helpers

def _origin(request) -> str:
    # absolute site root, no trailing slash
    return request.build_absolute_uri('/').rstrip('/')

def _fq(*, origin: str, path: str) -> str:
    # join origin with path like "likes/<uuid>"
    return f"{origin}/{path.lstrip('/')}"

def get_author_for_user(user):
    return get_object_or_404(Author, user=user)

def get_entry(author_serial, entry_serial):
    author = get_object_or_404(Author, id=author_serial)
    return get_object_or_404(Entry, id=entry_serial, author=author)



def can_view_entry(user, entry):
    if getattr(entry, "is_deleted", False) or entry.visibility == "DELETED":
        return user.is_authenticated and (user.is_staff or user == entry.author.user)
    if entry.visibility in ("PUBLIC", "UNLISTED"):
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
        Follow.objects.get_or_create(
            from_author=from_author, to_author=to_author,
            defaults={'status': 'pending'}
        )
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
    Like.objects.create(
        id=like_id,
        author=me_author,
        author_fqid=me_author.url,
        published=timezone.now(),
        object=object_fqid,
    )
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
    Like.objects.create(
        id=like_id,
        author=me_author,
        author_fqid=me_author.url,
        published=timezone.now(),
        object=comment_fqid,
    )
    return True

# Comment

@transaction.atomic
def add_comment(*, request, me_author, entry_fqid, text: str):
    """
    Create a Comment for entry_fqid by me_author with given text.
    """
    comment_id = _fq(origin=_origin(request), path=f"comments/{uuid4()}")
    Comment.objects.create(
        id=comment_id,
        author=me_author,
        author_fqid=me_author.url,
        comment=text,
        content_type="text/plain",
        published=timezone.now(),
        entry=entry_fqid,
    )
    return True
