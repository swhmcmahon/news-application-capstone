from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Article, CustomUser, Newsletter


class RegisterForm(UserCreationForm):
    """
    Self-service registration. Editor accounts carry approval authority
    over other people's work, so they're deliberately not self-service -
    an existing staff member creates those from /admin/.
    """

    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=[
        (CustomUser.Role.READER, 'Reader'),
        (CustomUser.Role.JOURNALIST, 'Journalist'),
    ])

    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'role', 'password1', 'password2')


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ('title', 'content', 'publisher')

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        if author is not None:
            self.fields['publisher'].queryset = author.affiliated_publishers.all()
        self.fields['publisher'].required = False


class NewsletterForm(forms.ModelForm):
    class Meta:
        model = Newsletter
        fields = ('title', 'description', 'articles')

    def __init__(self, *args, author=None, **kwargs):
        super().__init__(*args, **kwargs)
        if author is not None:
            self.fields['articles'].queryset = Article.objects.filter(approved=True)
