# entries/views.py
import re
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseForbidden, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from authors.models import Author
from .constants import PUBLIC, DELETED, DEFAULT_CONTENT_TYPE
from .forms import EntryForm
from .models import Entry


def _get_author_or_404(identifier: str) -> Author:
    """
    Accepts either:
      - full author FQID (starts with http), OR
      - the trailing 'serial' (UUID-like) portion.
    Looks up the Author.id (FQID) accordingly.
    """
    s = str(identifier).strip()
    if s.startswith("http://") or s.startswith("https://"):
        return get_object_or_404(Author, id=s)

    serial = s.strip("/")
    # Match either .../authors/<serial>/ or .../authors/<serial>
    return get_object_or_404(
        Author,
        id__regex=rf"/authors/{re.escape(serial)}/?$",
    )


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
    return getattr(entry.author, "user_id", None) == request.user.id


@login_required
def entry_create(request, author_serial):
    author = _get_author_or_404(author_serial)
    if not _can_manage(request, author):
        return HttpResponseForbidden("You cannot create entries for this author.")

    if request.method == "POST":
        form = EntryForm(request.POST)
        if form.is_valid():
            entry: Entry = form.save(commit=False)
            entry.author = author
            entry.content_type = DEFAULT_CONTENT_TYPE
            entry.visibility = PUBLIC
            entry.is_deleted = False
            entry.save()
            return HttpResponseRedirect(entry.get_absolute_url())
    else:
        form = EntryForm()

    return render(request, "entries/create.html", {"author": author, "form": form})


def entry_detail(request, author_serial, entry_id):
    author = _get_author_or_404(author_serial)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not _can_view_deleted(request, entry):
        raise Http404("Entry not found.")

    return render(
        request,
        "entries/detail.html",
        {"author": author, "entry": entry},
    )


@login_required
def entry_edit(request, author_serial, entry_id):
    author = _get_author_or_404(author_serial)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not _can_manage(request, author):
        return HttpResponseForbidden("You cannot edit this entry.")

    if entry.is_deleted:
        return HttpResponseForbidden("Cannot edit a deleted entry.")

    if request.method == "POST":
        form = EntryForm(request.POST, instance=entry)
        if form.is_valid():
            entry = form.save(commit=False)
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
def entry_delete(request, author_serial, entry_id):
    author = _get_author_or_404(author_serial)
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
        followed_ids = list(Follow.objects.filter(follower=current_user).values_list("from_author", flat=True))

        followers_of_me = set(Follow.objects.filter(followee=current_user).values_list("to_author", flat=True))

        mutual_ids = set(followed_ids) & followers_of_me

        public_entries   = base.filter(visibility=PUBLIC)
        unlisted_entries = base.filter(visibility=UNLISTED, author_id__in=followed_ids)
        friends_entries  = base.filter(visibility=FRIENDS,  author_id__in=mutual_ids)

        visible = (public_entries | unlisted_entries | friends_entries).distinct()



    visible = visible.order_by("-updated_at", "-published_at")[:50]

    return render(request, "entries/stream.html", {"entries": visible})