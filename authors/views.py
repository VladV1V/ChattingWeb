from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404

from authors.models import Author

# Create your views here.
def list_authors(request):
    authors = Author.objects.all()
    data = [
        {
            "type": "author",
            "id": author.id,
            "host": author.host,
            "displayName": author.displayName,
            "github": author.github or "",
            "profileImage": "",  # optional for now
            "web": f"{author.host}authors/{author.id.split('/')[-2]}/"
        }
        for author in authors
    ]
    return JsonResponse({"type": "authors", "authors": data})

def get_author(request, author_id):
    # author_id will be the full FQID (e.g., "http://localhost:8001/api/authors/abc123/")
    author = get_object_or_404(Author, id=author_id)
    data = {
        "type": "author",
        "id": author.id,
        "host": author.host,
        "displayName": author.displayName,
        "github": author.github or "",
        "profileImage": "",
        "web": f"{author.host}authors/{author.id.split('/')[-2]}/"
    }
    return JsonResponse(data)