from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from authors.models import Author
from .models import Entry
from .forms import EntryForm
from .constants import PUBLIC, DELETED

# Try to use central permissions; fall back to safe defaults if not wired yet.
try:
    from permissions import can_view_entry, can_edit_entry
except Exception:
    def can_view_entry(user, entry):
        if entry.is_deleted or entry.visibility == DELETED:
            return bool(user and user.is_staff)
        # public or owner
        return (entry.visibility == PUBLIC) or (
            user and getattr(entry.author, "user", None) == user
        )

    def can_edit_entry(user, entry):
        return bool(user and (getattr(entry.author, "user", None) == user or user.is_staff))

def _get_author_or_404(identifier):
    # support either Author.serial or pk
    try:
        return Author.objects.get(serial=identifier)
    except Exception:
        return get_object_or_404(Author, pk=identifier)

@login_required
def entry_create(request, author_serial):
    author = _get_author_or_404(author_serial)
    # Only owner (or staff) can create for this author
    if hasattr(author, "user") and author.user != request.user and not request.user.is_staff:
        return HttpResponseForbidden("You can only create entries for yourself.")
    form = EntryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        entry = form.save(commit=False)
        entry.author = author
        entry.visibility = PUBLIC
        entry.save()
        messages.success(request, "Entry published.")
        return redirect(entry.get_absolute_url())
    return render(request, "entries/create.html", {"form": form, "author": author})

def entry_detail(request, author_serial, entry_id):
    author = _get_author_or_404(author_serial)
    entry = get_object_or_404(Entry, id=entry_id, author=author)
    if not can_view_entry(request.user if request.user.is_authenticated else None, entry):
        # hide existence if not allowed
        raise Http404()
    return render(request, "entries/detail.html", {"entry": entry, "author": author})

@login_required
def entry_edit(request, author_serial, entry_id):
    author = _get_author_or_404(author_serial)
    entry = get_object_or_404(Entry, id=entry_id, author=author)
    if not can_edit_entry(request.user, entry):
        return HttpResponseForbidden("You can't edit this entry.")
    form = EntryForm(request.POST or None, instance=entry)
    if request.method == "POST" and form.is_valid():
        form.save()  # keeps same ID; updates updated_at
        messages.success(request, "Entry updated.")
        return redirect(entry.get_absolute_url())
    return render(request, "entries/edit.html", {"form": form, "entry": entry, "author": author})

@login_required
def entry_delete(request, author_serial, entry_id):
    author = _get_author_or_404(author_serial)
    entry = get_object_or_404(Entry, id=entry_id, author=author)
    if not can_edit_entry(request.user, entry):
        return HttpResponseForbidden("You can't delete this entry.")
    if request.method == "POST":
        entry.is_deleted = True
        entry.visibility = DELETED
        entry.save(update_fields=["is_deleted", "visibility", "updated_at"])
        messages.success(request, "Entry deleted (soft-delete).")
        # send them to author's profile (Owner A will build), fallback home:
        return redirect(reverse("entries:create", args=[author_serial]))
    # simple confirm page
    return render(request, "entries/delete.html", {"entry": entry, "author": author})
