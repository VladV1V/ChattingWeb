from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from .models import Author
from django import forms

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