"""
Signal handlers for the news app.

Two independent things happen here:

1. Whenever a CustomUser is saved, their group membership is synced to
   match their `role` field (Reader/Editor/Journalist groups, created by
   the `create_groups` management command).

2. Whenever an Article transitions from unapproved to approved, a custom
   `article_approved` signal fires, which emails the journalist's/
   publisher's subscribers and POSTs the article to our own
   /api/approved/ endpoint (Option 1 from the task: Django Signals).
"""
import logging

import requests
from django.contrib.auth.models import Group
from django.core.mail import send_mail
from django.db.models.signals import Signal, post_save, pre_save
from django.dispatch import receiver
from django.urls import reverse

from .models import Article, CustomUser

logger = logging.getLogger(__name__)

# Fired once, only on the False -> True approval transition.
article_approved = Signal()

ROLE_TO_GROUP = {
    CustomUser.Role.READER: 'Reader',
    CustomUser.Role.EDITOR: 'Editor',
    CustomUser.Role.JOURNALIST: 'Journalist',
}


@receiver(post_save, sender=CustomUser)
def sync_role_group(sender, instance, **kwargs):
    """Put the user in the group that matches their role, and no other."""
    group_name = ROLE_TO_GROUP.get(instance.role)
    if not group_name:
        return
    try:
        target_group = Group.objects.get(name=group_name)
    except Group.DoesNotExist:
        # `create_groups` hasn't been run yet (e.g. first migrate); skip.
        return
    other_group_names = [name for name in ROLE_TO_GROUP.values() if name != group_name]
    instance.groups.remove(*Group.objects.filter(name__in=other_group_names))
    instance.groups.add(target_group)


@receiver(pre_save, sender=Article)
def _cache_previous_approval_state(sender, instance, **kwargs):
    if instance.pk:
        previous = Article.objects.filter(pk=instance.pk).values_list(
            'approved', flat=True
        ).first()
        instance._previous_approved = bool(previous)
    else:
        instance._previous_approved = False


@receiver(post_save, sender=Article)
def _fire_approval_signal(sender, instance, created, **kwargs):
    was_approved = getattr(instance, '_previous_approved', False)
    if instance.approved and not was_approved:
        article_approved.send(sender=Article, article=instance)


@receiver(article_approved)
def notify_subscribers_and_log_externally(sender, article, **kwargs):
    _email_subscribers(article)
    _post_to_approved_endpoint(article)


def _email_subscribers(article):
    """Email everyone subscribed to the article's journalist or publisher."""
    recipients = set(
        CustomUser.objects.filter(subscriptions_journalists=article.author)
        .exclude(email='')
        .values_list('email', flat=True)
    )
    if article.publisher_id:
        recipients |= set(
            CustomUser.objects.filter(subscriptions_publishers=article.publisher)
            .exclude(email='')
            .values_list('email', flat=True)
        )
    if not recipients:
        return
    try:
        send_mail(
            subject=f'New article: {article.title}',
            message=(
                f'{article.author.get_full_name() or article.author.username} '
                f'just published "{article.title}".\n\n{article.content}'
            ),
            from_email=None,  # falls back to DEFAULT_FROM_EMAIL
            recipient_list=list(recipients),
            fail_silently=False,
        )
    except Exception:
        logger.exception('Failed to email subscribers for article %s', article.pk)


def _post_to_approved_endpoint(article):
    """
    Simulate sharing the approved article externally by POSTing it to our
    own /api/approved/ endpoint. Failures are logged, not raised, so a
    down/unreachable server never blocks the editor's approval action.
    """
    from django.conf import settings

    url = settings.SITE_BASE_URL.rstrip('/') + reverse('news_api:approved-log')
    payload = {
        'article': article.pk,
        'title': article.title,
        'author': article.author.username,
        'publisher': article.publisher.name if article.publisher_id else None,
    }
    try:
        requests.post(url, json=payload, timeout=3)
    except requests.RequestException:
        logger.exception('Failed to POST approved article %s to %s', article.pk, url)
