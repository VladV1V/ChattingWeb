import uuid

from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect

from authors.models import Author
from authors.utils import build_author_fqid


# Create your views here.
def list_authors(request):
    page = int(request.GET.get('page', 1))
    size = int(request.GET.get('size', 10))

    authors = Author.objects.all()
    paginator = Paginator(authors, size)
    page_obj = paginator.get_page(page)

    authors_data = []
    for a in page_obj:
        # Extract UUID from FQID
        uuid_part = a.id.rstrip('/').split('/')[-1]
        web_url = request.build_absolute_uri(f"/authors/{uuid_part}")

        authors_data.append({
            "type": "author",
            "id": a.id,
            "host": a.host,
            "displayName": a.displayName,
            "github": a.github or "",
            "profileImage": a.profileImage.strip(),
            "web": web_url
        })

    return JsonResponse({
        "type": "authors",
        "authors": authors_data
    })

def get_author(request, author_id): # TODO: Cant get author yet.
    author = get_object_or_404(Author, id=author_id)

    uuid_part = author_id.rstrip('/').split('/')[-1]

    web_url = request.build_absolute_uri(f"/authors/{uuid_part}")

    data = {
        "type": "author",
        "id": author.id,
        "host": author.host,
        "displayName": author.displayName,
        "github": author.github or "",
        "profileImage": author.profileImage,
        "web": web_url
    }
    return JsonResponse(data)

def signup_view(request): # Signup works
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['password']
        display_name = request.POST['displayName']
        github = request.POST.get('github', '')
        profile_image = request.POST.get('profileImage', '').strip()

        user = User.objects.create_user(username=username, password=password)
        user.save()

        author_uuid = str(uuid.uuid4())
        fqid = build_author_fqid(request, author_uuid)
        host = request.build_absolute_uri('/api/')

        author = Author.objects.create(
            id=fqid,
            host=host,
            displayName=display_name,
            github=github,
            profileImage=profile_image,
            user=user
        )

        return redirect('login')

    return render(request, 'authors/signup.html')

def login_view(request): # TODO: Not works yet
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('authors_list')
        else:
            return render(request, 'authors/login.html', {
                'error': 'Invalid username or password'
            })
    return render(request, 'authors/login.html')