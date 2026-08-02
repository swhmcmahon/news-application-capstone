from rest_framework import serializers

from .models import ApprovedArticleLog, Article, CustomUser, Newsletter, Publisher


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'role')
        read_only_fields = ('id', 'role')


class PublisherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = ('id', 'name', 'description', 'editors', 'journalists')


class ArticleSerializer(serializers.ModelSerializer):
    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_username = serializers.CharField(source='author.username', read_only=True)
    publisher_name = serializers.CharField(source='publisher.name', read_only=True, default=None)

    class Meta:
        model = Article
        fields = (
            'id', 'title', 'content', 'author', 'author_username',
            'publisher', 'publisher_name', 'created_at', 'approved',
            'approved_at', 'approved_by',
        )
        read_only_fields = ('id', 'author', 'created_at', 'approved_at', 'approved_by')

    def validate(self, attrs):
        request = self.context.get('request')
        if request is not None and attrs.get('approved'):
            user = request.user
            if not (user.is_authenticated and user.is_editor()):
                raise serializers.ValidationError({'approved': 'Only editors can approve articles.'})
        return attrs

    def validate_publisher(self, publisher):
        request = self.context.get('request')
        if publisher is not None and request is not None:
            user = request.user
            if user.is_authenticated and not publisher.journalists.filter(pk=user.pk).exists():
                raise serializers.ValidationError(
                    'You must be affiliated with this publisher to post under it.'
                )
        return publisher


class NewsletterSerializer(serializers.ModelSerializer):
    author = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Newsletter
        fields = ('id', 'title', 'description', 'created_at', 'author', 'articles')
        read_only_fields = ('id', 'author', 'created_at')


class ApprovedArticleLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApprovedArticleLog
        fields = ('id', 'article', 'logged_at')
        read_only_fields = ('id', 'logged_at')
