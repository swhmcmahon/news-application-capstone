from django.core.management import call_command
from django.test import TestCase

from news.models import Article, CustomUser, Newsletter, Publisher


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
