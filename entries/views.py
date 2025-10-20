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

from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db import IntegrityError, transaction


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


def entry_detail(request, author_id, entry_id):
    author = get_author_or_404(author_id)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not _can_view_deleted(request, entry):
        raise Http404("Entry not found.")

    return render(
        request,
        "entries/detail.html",
        {"author": author, "entry": entry},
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
        followed_ids = list(Follow.objects.filter(follower=current_user).values_list("from_author", flat=True))

        followers_of_me = set(Follow.objects.filter(followee=current_user).values_list("to_author", flat=True))

        mutual_ids = set(followed_ids) & followers_of_me

        public_entries   = base.filter(visibility=PUBLIC)
        unlisted_entries = base.filter(visibility=UNLISTED, author_id__in=followed_ids)
        friends_entries  = base.filter(visibility=FRIENDS,  author_id__in=mutual_ids)

        visible = (public_entries | unlisted_entries | friends_entries).distinct()



    visible = visible.order_by("-updated_at", "-published_at")[:50]

    return render(request, "entries/stream.html", {"entries": visible})



def _can_like(request, entry: Entry) -> bool:
    """
    You can like if:
      - Entry is not deleted (or you are staff), AND
      - You can access it by your current rules:
          * PUBLIC: anyone
          * Own entry (logged-in user == entry.author.user)
          * Staff: always
    (If you later add FRiENDS/UNLISTED checks for detail views, extend here.)
    """
    if entry.is_deleted and not (request.user.is_authenticated and request.user.is_staff):
        return False

    # Staff can always like visible/not-deleted content.
    if request.user.is_authenticated and request.user.is_staff:
        return True

    # PUBLIC is visible to everyone (including anonymous), but liking requires login.
    if entry.visibility == PUBLIC:
        return request.user.is_authenticated

    # Author themself can like their own entry (requires login).
    if request.user.is_authenticated and getattr(entry.author, "user_id", None) == request.user.id:
        return True

    # Otherwise, default to disallow (extend with FRiENDS/UNLISTED rules if needed).
    return False


@login_required
@require_POST
def entry_like_toggle(request, author_id, entry_id):
    author = get_author_or_404(author_id)
    entry = get_object_or_404(Entry, id=entry_id, author=author)

    if not _can_like(request, entry):
        return HttpResponseForbidden("You cannot like this entry.")

    current_author = getattr(request.user, "author", None)
    if current_author is None:
        return HttpResponseForbidden("You must be an author to like entries.")

    from .models import Like

    # Toggle behavior: if liked -> unlike, else -> like
    existing = Like.objects.filter(entry=entry, author=current_author)
    if existing.exists():
        existing.delete()
        messages.success(request, "Removed your like.")
    else:
        try:
            with transaction.atomic():
                Like.objects.create(entry=entry, author=current_author)
            messages.success(request, "You liked this entry.")
        except IntegrityError:
            # In case of race-condition duplicate like; just ignore.
            messages.info(request, "You already like this entry.")

    # Redirect back to entry detail
    return HttpResponseRedirect(entry.get_absolute_url())
