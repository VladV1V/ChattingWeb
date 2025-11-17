# Used cursor to generate code and fix some issues. 
import re
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import Http404, HttpResponseForbidden, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.db.models import Count
from django.utils import timezone
import requests
from authors.models import Author
from authors.utils import build_entry_object, send_to_remote_inbox, get_author_api_root, get_author_serial
from entries.constants import PUBLIC, DELETED, DEFAULT_CONTENT_TYPE, UNLISTED, FRIENDS
from entries.models import Entry
from social import services as svc
from social.models import Follow, Like, Comment, EntryDelivery
from .forms import EntryForm

def get_author_or_404(author_id):
    return get_object_or_404(Author, id=author_id)

def _can_manage(request, author: Author) -> bool:
    """Logged-in user can manage if they own the author or are staff."""
    if not request.user.is_authenticated:
        return False
    if request.user.is_staff:
        return True
    return getattr(author, "user_id", None) == request.user.id


def _can_view_deleted(request, entry: Entry) -> bool:
    """Only the entry author (local user) or staff can see deleted entries."""
    if not entry.is_deleted:
        return True
    if not request.user.is_authenticated:
        return False
    if request.user.is_staff:
        return True
    return False

def can_view_mine(request, entry: Entry) -> bool:
    if entry.is_deleted:
        return _can_view_deleted(request, entry)
    if not request.user.is_authenticated:
        return False
    return getattr(entry.author, "user_id", None) == request.user.id


@login_required
def entry_create(request, author_id):
    author = get_author_or_404(author_id)
    if not _can_manage(request, author):
        return HttpResponseForbidden("You cannot create entries for this author.")

    if request.method == "POST":
        form = EntryForm(request.POST, request.FILES)
        if form.is_valid():
            entry: Entry = form.save(commit=False)
            entry.author = author
            markdown = request.POST.get("markdown")
            entry.content_type = "text/markdown" if markdown else "text/plain"
            if entry.visibility == DELETED:
                entry.is_deleted = True
            else:
                entry.is_deleted = False
            entry.save()

            push_entry_to_followers(entry) # TODO: Doesnt work

            return HttpResponseRedirect(entry.get_absolute_url())
    else:
        form = EntryForm()

    return render(request, "entries/create.html", {"author": author, "form": form})


def entry_detail(request, author_id, entry_id):
    author = get_object_or_404(Author, id=author_id)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    # visibility gate
    if not svc.can_view_entry(request.user, entry):
        raise Http404("Entry not found.")

    # FQIDs / sharing
    _, entry_aliases = svc.entry_fqid_aliases(entry, request)
    local_entry_url = request.build_absolute_uri(entry.get_absolute_url())
    share_url = local_entry_url
    can_share = (getattr(entry, "visibility", None) in {"PUBLIC", "UNLISTED"}) and (
        not getattr(entry, "is_deleted", False)
    )

    remote = svc._is_remote_author(entry.author)
    if remote:
        api_root = get_author_api_root(entry.author)
        if api_root:
            author_serial = get_author_serial(entry.author)
            entry_serial = entry.id

            likes_url = f"{api_root}/authors/{author_serial}/entries/{entry_serial}/likes"
            likes_response = requests.get(likes_url, timeout=5)
            likes_data = likes_response.json().get('likes', [])
            likes_qs = likes_data
            
            comments_url = f"{api_root}/authors/{author_serial}/entries/{entry_serial}/comments" 
            comments_response = requests.get(comments_url, timeout=5)
            comments_data = comments_response.json().get('comments', [])
            comments_qs = comments_data
    else:
        # data
        likes_qs = Like.objects.filter(object__in=entry_aliases).order_by("published")
        comments_qs = Comment.objects.filter(entry__in=entry_aliases).order_by("published")

    # permissions
    user_can_like = svc.can_like_entry(request.user, entry)
    user_can_comment = svc.can_comment_on(request.user, entry)

    # entry-level "already liked"
    user_already_liked = False
    me_author = None
    if request.user.is_authenticated and user_can_like:
        try:
            me_author = svc.get_author_for_user(request.user)
            user_already_liked = Like.objects.filter(
                author=me_author, object__in=entry_aliases
            ).exists()
        except Exception:
            user_already_liked = False

    # --- comment like counts + per-comment "already liked" ---
    comment_like_counts = {}
    comments_already_liked = set()
    if isinstance(comments_qs, list):
        comment_ids = [comment['id'] for comment in comments_qs]
    else:
        comment_ids = list(comments_qs.values_list("id", flat=True))

    if comment_ids:
        # counts
        for row in (
            Like.objects.filter(object__in=comment_ids)
            .values("object")
            .annotate(cnt=Count("id"))
        ):
            comment_like_counts[row["object"]] = row["cnt"]

        # which ones this user already liked
        if me_author:
            comments_already_liked = set(
                Like.objects.filter(author=me_author, object__in=comment_ids).values_list(
                    "object", flat=True
                )
            )

    # attach counts to each comment for template simplicity
    for c in comments_qs:
        c.likes_count = comment_like_counts.get(c.id, 0)

    # URLs
    like_create_url = reverse(
        "social:create_entry_like",
        kwargs={"author_serial": str(author.id), "entry_serial": str(entry.id)},
    )
    comment_create_url = reverse(
        "social:create_entry_comment",
        kwargs={"author_serial": str(author.id), "entry_serial": str(entry.id)},
    )

    return render(
        request,
        "entries/detail.html",
        {
            "author": author,
            "entry": entry,
            "likes": likes_qs,
            "likes_count": likes_qs.count(),
            "comments": comments_qs,
            "user_can_like": user_can_like,
            "user_can_comment": user_can_comment,
            "user_already_liked": user_already_liked,
            "comments_already_liked": comments_already_liked,  # <- used to disable per-comment button
            "like_create_url": like_create_url,
            "comment_create_url": comment_create_url,
            "share_url": share_url,
            "can_share": can_share,
            "current_path": request.get_full_path(),  # for PRG "next"
        },
    )

@login_required
def entry_edit(request, author_id, entry_id):
    author = get_author_or_404(author_id)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not _can_manage(request, author):
        return HttpResponseForbidden("You cannot edit this entry.")

    if entry.is_deleted:
        return HttpResponseForbidden("Cannot edit a deleted entry.")

    if request.method == "POST":
        form = EntryForm(request.POST, request.FILES, instance=entry)
        if form.is_valid():
            entry = form.save(commit=False)
            markdown = request.POST.get("markdown")
            entry.content_type = "text/markdown" if markdown else "text/plain"
            if entry.visibility == DELETED:
                entry.is_deleted = True
            else:
                entry.is_deleted = False
            entry.save()

            push_entry_to_followers(entry) # TODO: Doesnt work

            return HttpResponseRedirect(entry.get_absolute_url())
    else:
        form = EntryForm(instance=entry)

    return render(
        request,
        "entries/edit.html",
        {"author": author, "entry": entry, "form": form},
    )


@login_required
def entry_delete(request, author_id, entry_id):
    author = get_author_or_404(author_id)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not _can_manage(request, author):
        return HttpResponseForbidden("You cannot delete this entry.")

    if request.method == "POST":
        entry.is_deleted = True
        entry.visibility = DELETED
        entry.save()

        push_entry_to_followers(entry)  # Will send with DELETED visibility TODO: Doesnt work

        return HttpResponseRedirect("/")

    return render(request, "entries/delete.html", {"author": author, "entry": entry})


@login_required
def stream(request):
    current_user = getattr(request.user, "author", None)
    base = Entry.objects.filter(is_deleted=False).select_related("author")

    if current_user is None:
        visible = base.filter(visibility=PUBLIC)
    else:
        followed_ids = list(
            Follow.objects.filter(from_author=current_user, status="approved").values_list("to_author_id", flat=True))

        followers_of_me = set(
            Follow.objects.filter(to_author=current_user, status="approved").values_list("from_author_id", flat=True))

        mutual_ids = set(followed_ids) & followers_of_me

        public_entries   = base.filter(visibility=PUBLIC)
        unlisted_entries = base.filter(visibility=UNLISTED, author_id__in=followed_ids)
        friends_entries  = base.filter(visibility=FRIENDS,  author_id__in=mutual_ids)

        visible = (public_entries | unlisted_entries | friends_entries).distinct()

    visible = visible.order_by("-updated_at", "-published_at")[:50]
    return render(request, "entries/stream.html", {"entries": visible})


@login_required
def create_entry(request, author_id):
    author = get_object_or_404(Author, id=author_id, user=request.user)

    if request.method == 'POST':
        form = EntryForm(request.POST, request.FILES)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.author = author
            markdown = request.POST.get("markdown")
            entry.content_type = "text/markdown" if markdown else "text/plain"
            return HttpResponseRedirect(reverse('authors:author_profile', kwargs={'author_id': author.id}))
    else:
        form = EntryForm()

    return render(request, 'entries/create.html', {'form': form, 'author': author})


def _remote_inbox_for(author):
    api_root = get_author_api_root(author)
    if not api_root:
        return ""
    serial = get_author_serial(author)
    return f"{api_root}/authors/{serial}/inbox"


def _is_remote_recipient(entry_author, follower):
    if follower.user_id is None:
        return True
    follower_root = get_author_api_root(follower)
    author_root = get_author_api_root(entry_author)
    return bool(follower_root and follower_root != author_root)


def push_entry_to_followers(entry):
    visibility = str(entry.visibility or "").upper()
    deliveries = list(EntryDelivery.objects.filter(entry=entry).select_related("recipient"))
    history = {d.recipient for d in deliveries}
    recipients = set()
    if entry.is_deleted or visibility == DELETED:
        recipients |= history
    else:
        if visibility in {PUBLIC, UNLISTED, FRIENDS}:
            followers_qs = Follow.objects.filter(
                to_author=entry.author,
                status="approved",
            ).select_related("from_author")
            if visibility == FRIENDS:
                mutual_ids = set(
                    Follow.objects.filter(
                        from_author=entry.author,
                        status="approved",
                    ).values_list("to_author_id", flat=True)
                )
                followers_qs = followers_qs.filter(from_author_id__in=mutual_ids)
            for relation in followers_qs:
                follower = relation.from_author
                if _is_remote_recipient(entry.author, follower):
                    recipients.add(follower)
        recipients |= history
    if not recipients:
        return
    payload = build_entry_object(entry)
    visibility_value = visibility
    if entry.is_deleted and visibility_value != DELETED:
        visibility_value = DELETED
    for follower in recipients:
        inbox_url = _remote_inbox_for(follower)
        if not inbox_url:
            continue
        if send_to_remote_inbox(inbox_url, payload):
            EntryDelivery.objects.update_or_create(
                entry=entry,
                recipient=follower,
                defaults={
                    "last_visibility": visibility_value,
                    "last_sent_at": timezone.now(),
                },
            )
