"""URL routes for the JWT-authenticated REST API.

Registers the DRF viewsets from :mod:`news.api_views` on a router and
adds the JWT token-obtain/refresh endpoints alongside them.
"""

from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from django.urls import include, path

from .api_views import (
    ApprovedArticleLogView, ArticleViewSet, NewsletterViewSet, PublisherViewSet,
)

app_name = 'news_api'

router = DefaultRouter()
router.register('articles', ArticleViewSet, basename='article')
router.register('publishers', PublisherViewSet, basename='publisher')
router.register('newsletters', NewsletterViewSet, basename='newsletter')

urlpatterns = [
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('approved/', ApprovedArticleLogView.as_view(), name='approved-log'),
    path('', include(router.urls)),
]
