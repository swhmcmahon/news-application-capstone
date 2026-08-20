from unittest.mock import patch

import requests
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from news.models import Article, ApprovedArticleLog, CustomUser, Publisher


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class ArticleApprovalSignalTests(TestCase):
    """
    Approving an article (False -> True) should email subscribers and
    POST to our own /api/approved/ endpoint. requests.post is mocked so
    these tests don't depend on a live server (as the task instructions
    suggest: "use mocking for email or your /api/approved/ integration").
    """

    @classmethod
    def setUpTestData(cls):
        call_command('create_groups')
        cls.publisher = Publisher.objects.create(name='Daily Times')
        cls.journalist = CustomUser.objects.create_user(
            username='writer', password='pw', role=CustomUser.Role.JOURNALIST,
        )
        cls.publisher.journalists.add(cls.journalist)
        cls.editor = CustomUser.objects.create_user(
            username='editor1', password='pw', role=CustomUser.Role.EDITOR,
        )
        cls.subscriber = CustomUser.objects.create_user(
            username='reader1', password='pw', role=CustomUser.Role.READER,
            email='reader1@example.com',
        )
        cls.subscriber.subscriptions_journalists.add(cls.journalist)

    def setUp(self):
        self.article = Article.objects.create(
            title='Big story', content='Details...', author=self.journalist,
        )

    @patch('news.signals.requests.post')
    def test_approving_sends_email_to_subscribers(self, mock_post):
        self.article.approved = True
        self.article.approved_by = self.editor
        self.article.approved_at = timezone.now()
        self.article.save()

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('reader1@example.com', mail.outbox[0].to)
        self.assertIn('Big story', mail.outbox[0].subject)

    @patch('news.signals.requests.post')
    def test_approving_posts_to_own_api(self, mock_post):
        self.article.approved = True
        self.article.save()

        mock_post.assert_called_once()
        _, kwargs = mock_post.call_args
        self.assertEqual(kwargs['json']['article'], self.article.pk)
        self.assertIn('/api/approved/', mock_post.call_args[0][0])

    @patch('news.signals.requests.post')
    def test_saving_without_approval_change_does_not_notify(self, mock_post):
        self.article.content = 'Details, revised...'
        self.article.save()

        self.assertEqual(len(mail.outbox), 0)
        mock_post.assert_not_called()

    @patch('news.signals.requests.post')
    def test_resaving_an_already_approved_article_does_not_renotify(self, mock_post):
        self.article.approved = True
        self.article.save()
        mail.outbox.clear()
        mock_post.reset_mock()

        self.article.title = 'Big story (updated)'
        self.article.save()

        self.assertEqual(len(mail.outbox), 0)
        mock_post.assert_not_called()

    @patch(
        'news.signals.requests.post',
        side_effect=requests.exceptions.ConnectionError('network down'),
    )
    def test_a_failed_api_post_does_not_break_approval(self, mock_post):
        # Should not raise, even though the POST fails.
        self.article.approved = True
        self.article.save()
        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)

    @patch('news.signals.requests.post')
    def test_no_subscribers_means_no_email_sent(self, mock_post):
        lone_journalist = CustomUser.objects.create_user(
            username='writer2', password='pw', role=CustomUser.Role.JOURNALIST,
        )
        article = Article.objects.create(
            title='Quiet story', content='...', author=lone_journalist,
        )
        article.approved = True
        article.save()
        self.assertEqual(len(mail.outbox), 0)


class ApprovedArticleLogEndpointTests(TestCase):
    """The /api/approved/ endpoint itself, independent of the signal that calls it."""

    @classmethod
    def setUpTestData(cls):
        journalist = CustomUser.objects.create_user(
            username='writer3', password='pw', role=CustomUser.Role.JOURNALIST,
        )
        cls.article = Article.objects.create(
            title='Story', content='...', author=journalist,
        )

    def test_post_creates_a_log_entry_without_authentication(self):
        response = self.client.post(
            '/api/approved/',
            {'article': self.article.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(ApprovedArticleLog.objects.count(), 1)

    def test_get_requires_authentication(self):
        response = self.client.get('/api/approved/')
        self.assertEqual(response.status_code, 401)
