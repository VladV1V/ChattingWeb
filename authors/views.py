from django.core.paginator import Paginator
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django import forms
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm

from entries.models import Entry
from .models import Author
from social import services as follow_svc
from social.models import Follow
from social import services as svc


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