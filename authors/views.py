from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from django import forms
from django.shortcuts import render, get_object_or_404

from entries.models import Entry
from .models import Author
from social import services as follow_svc
from social.models import Follow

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
            return redirect('author_profile', author_id=author.id)
    else:
        form = ProfileEditForm(instance=author)
    return render(request, 'authors/edit_profile.html', {'form': form, 'author': author})


def profile_view(request, author_id):
    author = get_object_or_404(Author, id=author_id)

    # Story (4): Show public entries, newest first
    if request.user.is_authenticated and request.user.is_staff:
        posts = Entry.objects.filter(author=author).order_by('-published_at')
    elif request.user.is_authenticated and author.user_id != request.user.id:
        posts = Entry.objects.filter(
            author=author,
            visibility='PUBLIC'
        ).order_by('-published_at')
    elif request.user.is_authenticated and author.user_id == request.user.id:
        posts = Entry.objects.filter(author=author, is_deleted = False).order_by('-published_at')

    is_following = False
    if request.user.is_authenticated and hasattr(request.user, "author") and author.id != request.user.author.id:
        is_following = follow_svc.display_follow_for_viewer(request.user.author, author)

    return render(request, 'authors/profile.html', {
        'author': author,
        'posts': posts,
        'is_following': is_following,
    })

def authors_list_view(request):
    authors = Author.objects.all().order_by('display_name')
    paginator = Paginator(authors, 10)  # 10 per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    return render(request, 'authors/authors_list.html', {
        'page_obj': page_obj
    })