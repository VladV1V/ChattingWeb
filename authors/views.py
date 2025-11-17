import uuid

import requests
from django.core.paginator import Paginator
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django import forms
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from requests.auth import HTTPBasicAuth

from entries.models import Entry
from .models import Author
from social import services as follow_svc
from social.models import Follow
from social import services as svc
from .utils import get_remote_node_for_url
from authors.utils import get_author_api_root, get_author_serial


class ProfileEditForm(forms.ModelForm):
    class Meta:
        model = Author
        fields = ['display_name', 'bio', 'profile_image', 'github']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Tell us about yourself.'}),
        }


@login_required
def edit_profile(request, author_id):
    author = get_object_or_404(Author, id=author_id, user=request.user)
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, instance=author)
        if form.is_valid():
            form.save()
            return redirect('authors:author_profile', author_id=author.id)
    else:
        form = ProfileEditForm(instance=author)
    return render(request, 'authors/edit_profile.html', {'form': form, 'author': author})


def profile_view(request, author_id):
    author = get_object_or_404(Author, id=author_id)


    # The following request is revised from ChatGPT5, "How do I ensure old posts are shown?", Accessed 14-11-2025
    if author.user is None:
        try:
            api_root = get_author_api_root(author)
            serial = get_author_serial(author)

            if api_root and serial:
                posts_url = f"{api_root}/authors/{serial}/posts/"
                remote_node = get_remote_node_for_url(posts_url)

                r = requests.get(
                    posts_url,
                    headers={"Accept": "application/json"},
                    auth=HTTPBasicAuth(remote_node.username, remote_node.password),
                    timeout=10
                )

                if r.status_code == 200:
                    data = r.json()
                    items = data.get("items", [])
                    for post_json in items:
                        try:
                            entry = svc.build_entry_from_json(post_json, author)
                            entry.save()
                        except Exception as e:
                            print("Error saving remote post:", e)

        except Exception as e:
            print("Error fetching remote posts:", e)

    # Get all entries by this author (including deleted ones)
    all_entries = Entry.objects.filter(author=author , is_deleted=False).order_by('-published_at')

    #The following is revised from ChatGPT5, "how do I ensure this code hides FRIENDS posts from non-mutual followers and non-authors on the author profile?", Accessed 2-11-2025
    #If the viewer is not the author or a mutual friend, then hide FRIENDS posts from the profile 
    if not (
        request.user.is_authenticated
        and (
            (hasattr(request.user, "author") and request.user.author.id == author.id)
            or (hasattr(request.user, "author") and follow_svc.is_friend(author, request.user.author))
        )
    ):
        all_entries = all_entries.exclude(visibility="FRIENDS")
    
    
    # Filter only those the current user is allowed to see
    visible_posts = [
        entry for entry in all_entries
        if svc.can_view_entry(request.user, entry)
    ]

    is_following = False
    pending_requests_count = 0
    if request.user.is_authenticated and hasattr(request.user, "author"):
        if author.id != request.user.author.id:
            is_following = follow_svc.display_follow_for_viewer(request.user.author, author)
        else:
            pending_requests_count = Follow.objects.filter(to_author=author, status="pending").count()

    return render(request, 'authors/profile.html', {
        'author': author,
        'posts': visible_posts,
        'is_following': is_following,
        'pending_requests_count': pending_requests_count,
    })


def authors_list_view(request):
    authors = Author.objects.all().order_by('display_name')
    paginator = Paginator(authors, 10)  # 10 per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    return render(request, 'authors/authors_list.html', {
        'page_obj': page_obj
    })


def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            author = Author.objects.create(
                user=user,
                display_name=user.username,
                is_approved=False
            )
            messages.success(request, 'Account created! Waiting for admin approval.')
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'registration/signup.html', {'form': form})


@login_required
def pending_approval(request):
    if request.user.is_staff or (hasattr(request.user, 'author') and request.user.author.is_approved):
        return redirect('home')
    return render(request, 'authors/pending_approval.html')

# Show the find remote author form
@login_required
def find_remote_author_page(request):
    return render(request, 'authors/find_remote.html')

# Fetch and display a remote author's profile if succeeded
@login_required
def fetch_remote_author(request):
    if request.method != 'POST':
        return redirect('home')

    remote_url = request.POST.get('remote_author_url', '').strip()

    if not remote_url:
        messages.error(request, 'Please enter a valid URL')
        return redirect('authors:find_remote_author_page')

    # Ensure the URL is an API endpoint
    if '/api/authors/' not in remote_url:
        remote_url = remote_url.replace('/authors/', '/api/authors/')

    remote_url = remote_url.rstrip('/')

    remote_node = get_remote_node_for_url(remote_url)

    if not remote_node:
        messages.error(request, 'This node is not in our network. Ask your admin to add it.')
        return redirect('authors:find_remote_author_page')

    try:
        print(f"Fetching from: {remote_url}")

        response = requests.get(
            remote_url,
            auth=HTTPBasicAuth(remote_node.username, remote_node.password),
            headers={'Accept': 'application/json'},
            timeout=10
        )

        print(f"Response status: {response.status_code}")
        print(f"Response text: {response.text[:500]}")  # Print first 500 chars for debug

        if response.status_code == 200:
            try:
                author_data = response.json()
                print(f"Parsed author data: {author_data}")
            except ValueError as e:
                print(f"JSON parse error: {e}")
                messages.error(request, 'Remote node returned invalid JSON.')
                return redirect('authors:find_remote_author_page')

            # Extract UUID from URL
            author_uuid = remote_url.rstrip('/').split('/')[-1]
            print(f"Extracted UUID: {author_uuid}")

            # Validate UUID
            try:
                uuid.UUID(author_uuid)
            except ValueError:
                print(f"Invalid UUID: {author_uuid}")
                messages.error(request, 'Invalid author UUID in URL')
                return redirect('authors:find_remote_author_page')

            try:
                # Try to update existing author first
                try:
                    author = Author.objects.get(id=author_uuid)
                    print(f"Found existing author: {author.id}")
                    # Update fields
                    author.display_name = author_data.get('displayName', 'Unknown')
                    author.host = author_data.get('host', '')
                    author.url = author_data.get('id', author_data.get('url', remote_url))
                    author.github = author_data.get('github', '')
                    author.profile_image = author_data.get('profileImage', '')
                    author.bio = author_data.get('bio', '')
                    author.save()
                    created = False
                    print("Updated existing author")
                except Author.DoesNotExist:
                    print("Creating new author")
                    # Create new author
                    author = Author.objects.create(
                        id=author_uuid,
                        display_name=author_data.get('displayName', 'Unknown'),
                        host=author_data.get('host', ''),
                        url=author_data.get('id', author_data.get('url', remote_url)),
                        github=author_data.get('github', ''),
                        profile_image=author_data.get('profileImage', ''),
                        bio=author_data.get('bio', ''),
                        user=None,  # Remote authors don't have users
                    )
                    created = True
                    print(f"Created author: {author.id}")

                action = "Added" if created else "Updated"
                messages.success(request, f'{action} remote author: {author.display_name}')
                print(f"Redirecting to profile: {author.id}")
                return redirect('authors:author_profile', author_id=author.id)

            except Exception as e:
                print(f"Error saving author: {e}")
                import traceback
                traceback.print_exc()
                messages.error(request, f'Error saving author: {str(e)}')
                return redirect('authors:find_remote_author_page')

        else:
            print(f"Non-200 status: {response.status_code}")
            messages.error(request, f'Could not fetch author. Status: {response.status_code}')
            return redirect('authors:find_remote_author_page')

    except requests.exceptions.RequestException as e:
        print(f"Request error: {e}")
        messages.error(request, f'Network error: {str(e)}')
        return redirect('authors:find_remote_author_page')
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        messages.error(request, f'Error: {str(e)}')
        return redirect('authors:find_remote_author_page')

