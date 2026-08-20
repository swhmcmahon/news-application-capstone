from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Publisher(models.Model):
    """A curated publication that employs editors and journalists."""

    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    editors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='edited_publishers',
        blank=True,
        limit_choices_to={'role': 'editor'},
    )
    journalists = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='affiliated_publishers',
        blank=True,
        limit_choices_to={'role': 'journalist'},
    )

    def __str__(self):
        return self.name


class CustomUser(AbstractUser):
    """
    A user with a role (reader/journalist/editor). The role drives group
    membership (see news.signals) and which permissions the user has.
    """

    class Role(models.TextChoices):
        READER = 'reader', 'Reader'
        JOURNALIST = 'journalist', 'Journalist'
        EDITOR = 'editor', 'Editor'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.READER)

    # Reader-only fields: who this reader subscribes to.
    subscriptions_publishers = models.ManyToManyField(
        Publisher, related_name='subscribers', blank=True,
    )
    subscriptions_journalists = models.ManyToManyField(
        'self', symmetrical=False, related_name='subscribers',
        blank=True, limit_choices_to={'role': 'journalist'},
    )

    def is_reader(self):
        return self.role == self.Role.READER

    def is_journalist(self):
        return self.role == self.Role.JOURNALIST

    def is_editor(self):
        return self.role == self.Role.EDITOR

    def save(self, *args, **kwargs):
        """
        Reader-only fields (the subscription M2Ms) don't apply to
        journalists/editors, and a journalist's articles/newsletters
        (reverse FKs) don't apply to readers. M2M fields can't literally
        be set to None, so a non-reader's subscriptions are cleared to
        their empty-set equivalent instead, right after the row exists.
        """
        creating = self._state.adding
        super().save(*args, **kwargs)
        if not creating and not self.is_reader():
            self.subscriptions_publishers.clear()
            self.subscriptions_journalists.clear()

    def __str__(self):
        return self.username


class Article(models.Model):
    """
    A news article, always written by a journalist. If `publisher` is set,
    the article is published content of that publication; if left blank,
    it is an independent article released directly by the journalist.
    """

    title = models.CharField(max_length=255)
    content = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='articles', limit_choices_to={'role': 'journalist'},
    )
    publisher = models.ForeignKey(
        Publisher, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='articles',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_articles', limit_choices_to={'role': 'editor'},
    )

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.publisher_id and self.author_id:
            if not self.publisher.journalists.filter(pk=self.author_id).exists():
                raise ValidationError(
                    'The author must be affiliated with the selected publisher.'
                )

    def __str__(self):
        return self.title


class Newsletter(models.Model):
    """A curated collection of articles, created by journalists/editors."""

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='newsletters',
    )
    articles = models.ManyToManyField(Article, related_name='newsletters', blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class ApprovedArticleLog(models.Model):
    """
    Log of articles reported to the /api/approved/ endpoint. Stands in for
    an external syndication feed while keeping everything inside this
    project (see news.signals for what triggers the POST that creates
    these rows).
    """

    article = models.ForeignKey(
        Article, on_delete=models.CASCADE, related_name='approval_logs',
    )
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-logged_at']

    def __str__(self):
        return f'Approved log for "{self.article.title}"'
