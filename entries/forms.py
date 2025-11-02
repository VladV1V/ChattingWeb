# entries/forms.py
from django import forms
from .models import Entry
from .constants import VISIBILITY_CHOICES

class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ["title", "content","visibility","image"]  
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 140}),
            "content": forms.Textarea(attrs={"rows": 8}),
            "visibility": forms.Select(choices=VISIBILITY_CHOICES),
        }
