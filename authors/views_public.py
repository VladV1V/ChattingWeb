from django.shortcuts import render, get_object_or_404

from entries.models import Entry
from .models import Author


def profile_view(request, author_id):
    author = get_object_or_404(Author, id=author_id)

    # Story (4): Show public entries, newest first
    posts = Entry.objects.filter(
        author=author,
        visibility='PUBLIC'
    ).order_by('-published_at')

    return render(request, 'authors/profile.html', {
        'author': author,
        'posts': posts,
    })