from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase

from news.models import Article, CustomUser, Newsletter, Publisher
from news.views import has_editor_access


class ViewTestCase(TestCase):
    """Base class: creates one user of each role, matching the API tests."""

    @classmethod
    def setUpTestData(cls):
        call_command('create_groups')
        cls.publisher = Publisher.objects.create(name='Daily Times')
        cls.journalist = CustomUser.objects.create_user(
            username='journalist1', password='pw123456',
            role=CustomUser.Role.JOURNALIST,
        )
        cls.other_journalist = CustomUser.objects.create_user(
            username='journalist2', password='pw123456',
            role=CustomUser.Role.JOURNALIST,
        )
        cls.publisher.journalists.add(cls.journalist)
        cls.editor = CustomUser.objects.create_user(
            username='editor1', password='pw123456', role=CustomUser.Role.EDITOR,
        )
        cls.reader = CustomUser.objects.create_user(
            username='reader1', password='pw123456', role=CustomUser.Role.READER,
        )

    def login(self, user):
        self.client.force_login(user)


class ReviewQueueAccessTests(ViewTestCase):
    """The review queue used to 403 for editors whose group was missing,
    because it gated on the `news.change_article` permission rather than
    on being an editor. It now accepts an Editor by role or by group.
    """

    def setUp(self):
        self.article = Article.objects.create(
            title='Awaiting review', content='...', author=self.journalist,
        )

    def test_editor_can_open_the_review_queue(self):
        self.login(self.editor)
        response = self.client.get('/review/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Awaiting review')

    def test_editor_without_a_group_can_still_open_the_review_queue(self):
        """The reviewer's exact scenario: an editor account that never got
        put in the Editor group (created before the groups existed).
        """
        self.editor.groups.clear()
        self.assertFalse(self.editor.has_perm('news.change_article'))

        self.login(self.editor)
        response = self.client.get('/review/')
        self.assertEqual(response.status_code, 200)

    def test_editor_group_membership_alone_grants_access(self):
        """The task allows access by Editor role *or* Editor group, so the
        check accepts either.

        Group membership is derived from `role` (news.signals), and any
        save - including the `last_login` write on sign-in - re-derives
        it. So a group that disagrees with the role is a transient state
        the app corrects on purpose; assert on the access rule directly
        rather than driving it through a login that would normalise it.
        """
        grouped = CustomUser.objects.create_user(
            username='grouped', password='pw123456', role=CustomUser.Role.READER,
        )
        self.assertFalse(has_editor_access(grouped))

        grouped.groups.add(Group.objects.get(name='Editor'))
        self.assertTrue(has_editor_access(grouped))

    def test_superuser_can_open_the_review_queue(self):
        """Django grants superusers every permission, so the review queue
        shouldn't lock out an admin whose role field is still the default.
        """
        admin = CustomUser.objects.create_superuser(
            username='admin1', email='a@example.com', password='pw123456',
        )
        self.login(admin)
        response = self.client.get('/review/')
        self.assertEqual(response.status_code, 200)

    def test_journalist_cannot_open_the_review_queue(self):
        """Journalists hold `change_article` (to edit their own work), so a
        permission-based gate wrongly let them see everyone's drafts.
        """
        self.login(self.journalist)
        response = self.client.get('/review/')
        self.assertEqual(response.status_code, 403)

    def test_reader_cannot_open_the_review_queue(self):
        self.login(self.reader)
        response = self.client.get('/review/')
        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get('/review/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])

    @patch('news.signals.requests.post')
    def test_editor_can_approve_an_article(self, mock_post):
        self.login(self.editor)
        response = self.client.post(f'/review/{self.article.pk}/approve/')
        self.assertRedirects(response, '/review/')

        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)
        self.assertEqual(self.article.approved_by, self.editor)
        self.assertIsNotNone(self.article.approved_at)

    @patch('news.signals.requests.post')
    def test_editor_without_a_group_can_still_approve(self, mock_post):
        self.editor.groups.clear()
        self.login(self.editor)
        self.client.post(f'/review/{self.article.pk}/approve/')

        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)

    def test_journalist_cannot_approve_an_article(self):
        self.login(self.journalist)
        response = self.client.post(f'/review/{self.article.pk}/approve/')
        self.assertEqual(response.status_code, 403)

        self.article.refresh_from_db()
        self.assertFalse(self.article.approved)

    def test_reader_cannot_approve_an_article(self):
        self.login(self.reader)
        response = self.client.post(f'/review/{self.article.pk}/approve/')
        self.assertEqual(response.status_code, 403)

        self.article.refresh_from_db()
        self.assertFalse(self.article.approved)


class RoleGroupBackfillTests(TestCase):
    """Accounts created before the groups existed must get repaired, not
    left permanently without permissions.
    """

    def test_create_groups_backfills_an_existing_user(self):
        Group.objects.all().delete()
        editor = CustomUser.objects.create_user(
            username='stranded', password='pw123456',
            role=CustomUser.Role.EDITOR,
        )
        editor.groups.clear()

        call_command('create_groups')

        editor.refresh_from_db()
        self.assertTrue(editor.groups.filter(name='Editor').exists())
        self.assertTrue(editor.has_perm('news.change_article'))

    def test_saving_a_user_recreates_a_missing_group(self):
        Group.objects.all().delete()
        editor = CustomUser.objects.create_user(
            username='selfhealing', password='pw123456',
            role=CustomUser.Role.EDITOR,
        )
        self.assertTrue(editor.groups.filter(name='Editor').exists())


class EndToEndWorkflowTests(ViewTestCase):
    """The whole flow the reviewer wanted to exercise: a journalist writes,
    an editor approves, a reader reads, and the journalist edits.
    """

    @patch('news.signals.requests.post')
    def test_write_approve_read_and_edit(self, mock_post):
        # 1. Journalist writes an article.
        self.login(self.journalist)
        self.client.post('/articles/new/', {
            'title': 'Breaking news', 'content': 'The full story.',
        })
        article = Article.objects.get(title='Breaking news')
        self.assertFalse(article.approved)

        # It isn't public yet.
        self.login(self.reader)
        self.assertNotContains(self.client.get('/'), 'Breaking news')

        # 2. Editor approves it from the review queue.
        self.login(self.editor)
        self.assertContains(self.client.get('/review/'), 'Breaking news')
        self.client.post(f'/review/{article.pk}/approve/')
        article.refresh_from_db()
        self.assertTrue(article.approved)

        # 3. Reader can now see it, and it lands in their feed once they
        #    subscribe to the journalist who wrote it.
        self.login(self.reader)
        self.assertContains(self.client.get('/'), 'Breaking news')
        self.reader.subscriptions_journalists.add(self.journalist)
        self.assertContains(self.client.get('/my-feed/'), 'Breaking news')

        # 4. The journalist can still edit their own published article.
        self.login(self.journalist)
        response = self.client.post(f'/articles/{article.pk}/edit/', {
            'title': 'Breaking news (updated)', 'content': 'The fuller story.',
        })
        self.assertRedirects(response, f'/articles/{article.pk}/')
        article.refresh_from_db()
        self.assertEqual(article.title, 'Breaking news (updated)')


class SubscriptionsPageTests(ViewTestCase):
    """Regression test: manage_subscriptions used to crash for a real
    logged-in reader (SimpleLazyObject has no .objects).
    """

    def test_reader_can_load_the_subscriptions_page(self):
        self.login(self.reader)
        response = self.client.get('/subscriptions/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.journalist, response.context['journalists'])

    def test_non_reader_is_redirected_away(self):
        self.login(self.journalist)
        response = self.client.get('/subscriptions/', follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], '/')


class ArticleEditDeleteViewTests(ViewTestCase):
    def setUp(self):
        self.article = Article.objects.create(
            title='Draft', content='...', author=self.journalist,
        )
        self.edit_url = f'/articles/{self.article.pk}/edit/'
        self.delete_url = f'/articles/{self.article.pk}/delete/'

    def test_author_can_edit_their_own_article(self):
        self.login(self.journalist)
        response = self.client.post(
            self.edit_url, {'title': 'Updated', 'content': '...'},
        )
        self.assertRedirects(response, f'/articles/{self.article.pk}/')
        self.article.refresh_from_db()
        self.assertEqual(self.article.title, 'Updated')

    def test_editor_can_edit_any_article(self):
        self.login(self.editor)
        response = self.client.post(
            self.edit_url, {'title': 'Edited by editor', 'content': '...'},
        )
        self.assertRedirects(response, f'/articles/{self.article.pk}/')
        self.article.refresh_from_db()
        self.assertEqual(self.article.title, 'Edited by editor')

    def test_a_different_journalist_cannot_edit_the_article(self):
        self.login(self.other_journalist)
        response = self.client.get(self.edit_url)
        self.assertEqual(response.status_code, 403)

    def test_reader_cannot_edit_the_article(self):
        self.login(self.reader)
        response = self.client.get(self.edit_url)
        self.assertEqual(response.status_code, 403)

    def test_author_can_delete_their_own_article(self):
        self.login(self.journalist)
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, '/')
        self.assertFalse(Article.objects.filter(pk=self.article.pk).exists())

    def test_editor_can_delete_any_article(self):
        self.login(self.editor)
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, '/')
        self.assertFalse(Article.objects.filter(pk=self.article.pk).exists())

    def test_a_different_journalist_cannot_delete_the_article(self):
        self.login(self.other_journalist)
        response = self.client.post(self.delete_url)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=self.article.pk).exists())

    def test_reader_cannot_delete_the_article(self):
        self.login(self.reader)
        response = self.client.post(self.delete_url)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=self.article.pk).exists())

    def test_article_detail_shows_manage_links_only_to_author_and_editor(self):
        self.article.approved = True
        self.article.save()

        self.login(self.journalist)
        response = self.client.get(f'/articles/{self.article.pk}/')
        self.assertContains(response, self.edit_url)

        self.login(self.reader)
        response = self.client.get(f'/articles/{self.article.pk}/')
        self.assertNotContains(response, self.edit_url)


class NewsletterCreateViewTests(ViewTestCase):
    """Only journalists may create newsletters (editors may still manage
    existing ones, per the task's Editor group having no add_newsletter
    permission).
    """

    def test_journalist_can_load_the_create_form(self):
        self.login(self.journalist)
        response = self.client.get('/newsletters/new/')
        self.assertEqual(response.status_code, 200)

    def test_editor_cannot_load_the_create_form(self):
        self.login(self.editor)
        response = self.client.get('/newsletters/new/')
        self.assertEqual(response.status_code, 403)

    def test_reader_cannot_load_the_create_form(self):
        self.login(self.reader)
        response = self.client.get('/newsletters/new/')
        self.assertEqual(response.status_code, 403)


class NewsletterEditDeleteViewTests(ViewTestCase):
    def setUp(self):
        self.article = Article.objects.create(
            title='Feature', content='...', author=self.journalist, approved=True,
        )
        self.newsletter = Newsletter.objects.create(
            title='Weekly Roundup', description='...', author=self.journalist,
        )
        self.edit_url = f'/newsletters/{self.newsletter.pk}/edit/'
        self.delete_url = f'/newsletters/{self.newsletter.pk}/delete/'

    def test_author_can_edit_their_own_newsletter(self):
        self.login(self.journalist)
        response = self.client.post(self.edit_url, {
            'title': 'Updated Roundup', 'description': '...',
            'articles': [self.article.pk],
        })
        self.assertRedirects(response, f'/newsletters/{self.newsletter.pk}/')
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, 'Updated Roundup')

    def test_editor_can_edit_any_newsletter(self):
        self.login(self.editor)
        response = self.client.post(self.edit_url, {
            'title': 'Edited by editor', 'description': '...',
            'articles': [self.article.pk],
        })
        self.assertRedirects(response, f'/newsletters/{self.newsletter.pk}/')

    def test_a_different_journalist_cannot_edit_the_newsletter(self):
        self.login(self.other_journalist)
        response = self.client.get(self.edit_url)
        self.assertEqual(response.status_code, 403)

    def test_editor_can_delete_any_newsletter(self):
        self.login(self.editor)
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, '/newsletters/')
        self.assertFalse(Newsletter.objects.filter(pk=self.newsletter.pk).exists())

    def test_reader_cannot_delete_the_newsletter(self):
        self.login(self.reader)
        response = self.client.post(self.delete_url)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Newsletter.objects.filter(pk=self.newsletter.pk).exists())
