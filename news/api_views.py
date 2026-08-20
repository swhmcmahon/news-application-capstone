"""DRF viewsets backing the JWT-authenticated REST API under /api/."""

from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import ApprovedArticleLog, Article, Newsletter, Publisher
from .permissions import ArticlePermission, NewsletterPermission
from .serializers import (
    ApprovedArticleLogSerializer,
    ArticleSerializer,
    NewsletterSerializer,
    PublisherSerializer,
)


class ArticleViewSet(viewsets.ModelViewSet):
    """CRUD for articles; only approved articles are visible when listing."""

    serializer_class = ArticleSerializer
    permission_classes = [ArticlePermission]

    def get_queryset(self):
        if self.action == 'list':
            return Article.objects.filter(approved=True)
        return Article.objects.all()

    @action(detail=False, methods=['get'])
    def subscribed(self, request):
        """GET /api/articles/subscribed/ - approved articles from this
        reader's subscriptions.
        """
        user = request.user
        queryset = Article.objects.filter(approved=True).filter(
            Q(author__in=user.subscriptions_journalists.all())
            | Q(publisher__in=user.subscriptions_publishers.all())
        ).distinct()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def perform_update(self, serializer):
        instance = serializer.instance
        was_approved = instance.approved
        article = serializer.save()
        if not was_approved and article.approved:
            article.approved_by = self.request.user
            article.approved_at = timezone.now()
            article.save(update_fields=['approved_by', 'approved_at'])


class PublisherViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only listing of publishers for any authenticated user."""

    queryset = Publisher.objects.all()
    serializer_class = PublisherSerializer
    permission_classes = [permissions.IsAuthenticated]


class NewsletterViewSet(viewsets.ModelViewSet):
    """CRUD for newsletters, authored by whoever creates them."""

    queryset = Newsletter.objects.all()
    serializer_class = NewsletterSerializer
    permission_classes = [NewsletterPermission]

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class ApprovedArticleLogView(generics.ListCreateAPIView):
    """
    GET  -> list articles that have been reported as approved (auth required).
    POST -> log an approved article. Left open (AllowAny) because this is
    the endpoint our own server calls itself via news.signals when an
    editor approves an article - it stands in for an external syndication
    feed rather than exposing anything not already public once approved.
    """
    queryset = ApprovedArticleLog.objects.all()
    serializer_class = ApprovedArticleLogSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]
