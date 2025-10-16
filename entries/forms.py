# entries/forms.py
from django import forms
from .models import Entry

class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        # Keep Part 1 simple: title + content only (visibility/content_type handled in view/model defaults)
        fields = ["title", "content"]
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 140, "placeholder": "Title"}),
            "content": forms.Textarea(attrs={"rows": 8, "placeholder": "Write your post..."}),
        }
