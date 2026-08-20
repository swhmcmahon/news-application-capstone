"""URL routes for the server-rendered (non-API) views in the news app."""

from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'news'

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
    path('my-feed/', views.MyFeedView.as_view(), name='my_feed'),
    path('accounts/register/', views.register, name='register'),
    path(
        'accounts/login/',
        auth_views.LoginView.as_view(template_name='news/login.html'),
        name='login',
    ),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('articles/new/', views.ArticleCreateView.as_view(), name='article_create'),
    path(
        'articles/<int:pk>/', views.ArticleDetailView.as_view(),
        name='article_detail',
    ),
    path(
        'articles/<int:pk>/edit/', views.ArticleUpdateView.as_view(),
        name='article_edit',
    ),
    path(
        'articles/<int:pk>/delete/', views.ArticleDeleteView.as_view(),
        name='article_delete',
    ),
    path('review/', views.pending_review, name='pending_review'),
    path('review/<int:pk>/approve/', views.approve_article, name='approve_article'),
    path(
        'newsletters/', views.NewsletterListView.as_view(),
        name='newsletter_list',
    ),
    path(
        'newsletters/new/', views.NewsletterCreateView.as_view(),
        name='newsletter_create',
    ),
    path(
        'newsletters/<int:pk>/', views.NewsletterDetailView.as_view(),
        name='newsletter_detail',
    ),
    path(
        'newsletters/<int:pk>/edit/', views.NewsletterUpdateView.as_view(),
        name='newsletter_edit',
    ),
    path(
        'newsletters/<int:pk>/delete/', views.NewsletterDeleteView.as_view(),
        name='newsletter_delete',
    ),
    path('subscriptions/', views.manage_subscriptions, name='subscriptions'),
]
