"""Django admin registrations for the news app's models."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ApprovedArticleLog, Article, CustomUser, Newsletter, Publisher


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Adds the custom role/subscription fields to Django's built-in user admin."""

    fieldsets = UserAdmin.fieldsets + (
        ('Role & subscriptions', {
            'fields': ('role', 'subscriptions_publishers', 'subscriptions_journalists'),
        }),
    )
    list_display = ('username', 'email', 'role', 'is_staff')
    list_filter = UserAdmin.list_filter + ('role',)


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Admin view for publishers, with editor/journalist membership widgets."""

    list_display = ('name',)
    filter_horizontal = ('editors', 'journalists')


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Admin view for articles, filterable by approval status and publisher."""

    list_display = ('title', 'author', 'publisher', 'approved', 'created_at')
    list_filter = ('approved', 'publisher')
    search_fields = ('title', 'content')


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Admin view for newsletters and the articles bundled into them."""

    list_display = ('title', 'author', 'created_at')
    filter_horizontal = ('articles',)


@admin.register(ApprovedArticleLog)
class ApprovedArticleLogAdmin(admin.ModelAdmin):
    """Read-only-in-practice admin view of the approved-article audit log."""

    list_display = ('article', 'logged_at')
