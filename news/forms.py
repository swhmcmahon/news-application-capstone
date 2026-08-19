"""Forms for user registration, article submission, and newsletter creation."""

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Article, CustomUser, Newsletter


class RegisterForm(UserCreationForm):
    """Self-service registration, open to all roles including Editor."""

    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=[
        (CustomUser.Role.READER, 'Reader'),
        (CustomUser.Role.JOURNALIST, 'Journalist'),
        (CustomUser.Role.EDITOR, 'Editor'),
    ])

    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'role', 'password1', 'password2')


class ArticleForm(forms.ModelForm):
    """Article submission form, restricting publisher choices to the author's own."""

    class Meta:
        model = Article
        fields = ('title', 'content', 'publisher')

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        if author is not None:
            self.fields['publisher'].queryset = author.affiliated_publishers.all()
        self.fields['publisher'].required = False


class NewsletterForm(forms.ModelForm):
    """Newsletter creation form, restricting article choices to approved ones."""

    class Meta:
        model = Newsletter
        fields = ('title', 'description', 'articles')

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        if author is not None:
            self.fields['articles'].queryset = Article.objects.filter(approved=True)
