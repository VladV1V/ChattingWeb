# entries/forms.py
from django import forms
from .models import Entry

class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ["title", "content"]  
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 140}),
            "content": forms.Textarea(attrs={"rows": 8}),
        }
