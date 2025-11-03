# Used cursor to generate code and fix some issues. 
import re
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import Http404, HttpResponseForbidden, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from authors.models import Author
from .constants import PUBLIC, DELETED, DEFAULT_CONTENT_TYPE, UNLISTED, FRIENDS
from .forms import EntryForm
from .models import Entry
from social.models import Follow, Like, Comment

from django.http import Http404
from django.shortcuts import render, get_object_or_404
from django.urls import reverse

from authors.models import Author
from entries.models import Entry
from social import services as svc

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
            return HttpResponseRedirect(entry.get_absolute_url())
    else:
        form = EntryForm()

    return render(request, "entries/create.html", {"author": author, "form": form})


def entry_detail(request, author_id, entry_id):
    author = get_object_or_404(Author, id=author_id)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not svc.can_view_entry(request.user, entry):
        raise Http404("Entry not found.")

    entry_fqid = request.build_absolute_uri(entry.get_absolute_url())
    share_url = entry_fqid
    can_share = (entry.visibility in {PUBLIC, UNLISTED}) and (not entry.is_deleted)

    likes_qs = Like.objects.filter(object=entry_fqid).order_by("published")
    comments_qs = Comment.objects.filter(entry=entry_fqid).order_by("published")

    # ---- ADD THIS ---- Used cursor here (Help resolve issues with likes and comments).
    def resolve_display_name(fqid_or_id):
        """Try to map Like.author_fqid or Comment.author_fqid -> Author.display_name"""
        try:
            # extract the last segment after /authors/
            from urllib.parse import urlparse
            path = urlparse(str(fqid_or_id)).path
            author_uuid = path.rstrip('/').split('/')[-1]
            author_obj = Author.objects.filter(id=author_uuid).first()
            if author_obj:
                return author_obj.display_name
        except Exception:
            pass
        return str(fqid_or_id)

    for like in likes_qs:
        like.display_name = resolve_display_name(getattr(like, "author_fqid", None) or getattr(like, "author", None))

    for c in comments_qs:
        c.display_name = resolve_display_name(getattr(c, "author_fqid", None))
        # Attach like count for each comment
        try:
            c.likes_count = Like.objects.filter(object=c.id).count()
        except Exception:
            c.likes_count = 0
    
    # Determine comment-like permissions and flags per comment
    me = None
    if request.user.is_authenticated:
        try:
            me = svc.get_author_for_user(request.user)
        except Exception:
            me = None
    for c in comments_qs:
        c.user_can_like_comment = bool(me) and getattr(c, "author_id", None) != getattr(me, "id", None)
        if c.user_can_like_comment:
            try:
                c.user_already_liked = Like.objects.filter(author=me, object=c.id).exists()
            except Exception:
                c.user_already_liked = False
        else:
            c.user_already_liked = False
    # ---- END ADD ----

    user_can_like = svc.can_like_entry(request.user, entry)
    user_can_comment = svc.can_comment_on(request.user, entry)

    user_already_liked = False
    if request.user.is_authenticated and user_can_like:
        try:
            me_for_entry = svc.get_author_for_user(request.user)
            user_already_liked = Like.objects.filter(author=me_for_entry, object=entry_fqid).exists()
        except Exception:
            user_already_liked = False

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
            "like_create_url": like_create_url,
            "comment_create_url": comment_create_url,
            "share_url": share_url,
            "can_share": can_share,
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

    return render(request, 'entries/create_entry.html', {'form': form, 'author': author})