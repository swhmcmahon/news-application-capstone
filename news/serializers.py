"""DRF serializers for the news API.

Converts model instances to/from JSON for the endpoints in
:mod:`news.api_views`, and enforces a few API-level validation rules
(e.g. only editors may approve articles) that sit alongside the
model-level rules in :mod:`news.models`.
"""

from rest_framework import serializers

from .models import ApprovedArticleLog, Article, CustomUser, Newsletter, Publisher


class UserSerializer(serializers.ModelSerializer):
    """Read-mostly representation of a user, including their role."""

    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'role')
        read_only_fields = ('id', 'role')


class PublisherSerializer(serializers.ModelSerializer):
    """Publisher with its associated editors and journalists."""

    class Meta:
        model = Publisher
        fields = ('id', 'name', 'description', 'editors', 'journalists')


class ArticleSerializer(serializers.ModelSerializer):
    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_username = serializers.CharField(source='author.username', read_only=True)
    publisher_name = serializers.CharField(
        source='publisher.name', read_only=True, default=None,
    )

    class Meta:
        model = Article
        fields = (
            'id', 'title', 'content', 'author', 'author_username',
            'publisher', 'publisher_name', 'created_at', 'approved',
            'approved_at', 'approved_by',
        )
        read_only_fields = ('id', 'author', 'created_at', 'approved_at', 'approved_by')

    def validate(self, attrs):
        """Reject attempts to set ``approved=True`` by a non-editor."""
        request = self.context.get('request')
        if request is not None and attrs.get('approved'):
            user = request.user
            if not (user.is_authenticated and user.is_editor()):
                raise serializers.ValidationError(
                    {'approved': 'Only editors can approve articles.'}
                )
        return attrs

    def validate_publisher(self, publisher):
        """Require the requesting journalist to belong to the chosen publisher."""
        request = self.context.get('request')
        if publisher is not None and request is not None:
            user = request.user
            is_affiliated = publisher.journalists.filter(pk=user.pk).exists()
            if user.is_authenticated and not is_affiliated:
                raise serializers.ValidationError(
                    'You must be affiliated with this publisher to post under it.'
                )
        return publisher


class NewsletterSerializer(serializers.ModelSerializer):
    """Newsletter with its author and the articles it bundles together."""

    author = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Newsletter
        fields = ('id', 'title', 'description', 'created_at', 'author', 'articles')
        read_only_fields = ('id', 'author', 'created_at')


class ApprovedArticleLogSerializer(serializers.ModelSerializer):
    """Read-only log entry created via signal when an article is approved."""

    class Meta:
        model = ApprovedArticleLog
        fields = ('id', 'article', 'logged_at')
        read_only_fields = ('id', 'logged_at')
