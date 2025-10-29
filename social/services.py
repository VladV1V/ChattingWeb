from django.db import transaction
from .models import Follow, Like, Comment

def follow(from_author, to_author):
    if not from_author or not to_author or from_author == to_author:
        return False
    with transaction.atomic():
        obj, created = Follow.objects.get_or_create(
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
    return Follow.objects.filter(from_author=from_author, to_author=to_author, status="approved").exists()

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

def is_friend(from_author, to_author):
    return is_following(from_author, to_author) and is_following(to_author, from_author)