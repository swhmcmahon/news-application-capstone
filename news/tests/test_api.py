from unittest.mock import patch

from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase

from news.models import Article, CustomUser, Newsletter, Publisher


class AuthenticatedAPITestCase(APITestCase):
    """Base class: creates one user of each role and a JWT-auth helper."""

    @classmethod
    def setUpTestData(cls):
        call_command('create_groups')
        cls.publisher = Publisher.objects.create(name='Daily Times')
        cls.other_publisher = Publisher.objects.create(name='Rival Post')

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

    def authenticate(self, user):
        response = self.client.post(
            '/api/token/', {'username': user.username, 'password': 'pw123456'},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")


class TokenAuthTests(AuthenticatedAPITestCase):
    def test_obtaining_a_token_with_valid_credentials_succeeds(self):
        response = self.client.post(
            '/api/token/', {'username': 'reader1', 'password': 'pw123456'},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_obtaining_a_token_with_wrong_password_fails(self):
        response = self.client.post(
            '/api/token/', {'username': 'reader1', 'password': 'wrong'},
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ArticleListAndRetrieveTests(AuthenticatedAPITestCase):
    def setUp(self):
        self.approved = Article.objects.create(
            title='Approved story', content='...',
            author=self.journalist, approved=True,
        )
        self.unapproved = Article.objects.create(
            title='Draft story', content='...', author=self.journalist, approved=False,
        )

    def test_unauthenticated_request_is_rejected(self):
        response = self.client.get('/api/articles/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_list_only_returns_approved_articles(self):
        self.authenticate(self.reader)
        response = self.client.get('/api/articles/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [a['title'] for a in response.data]
        self.assertIn('Approved story', titles)
        self.assertNotIn('Draft story', titles)

    def test_author_can_retrieve_their_own_unapproved_article(self):
        self.authenticate(self.journalist)
        response = self.client.get(f'/api/articles/{self.unapproved.pk}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_other_reader_cannot_retrieve_an_unapproved_article(self):
        self.authenticate(self.reader)
        response = self.client.get(f'/api/articles/{self.unapproved.pk}/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class ArticleSubscribedEndpointTests(AuthenticatedAPITestCase):
    def setUp(self):
        self.subscribed_article = Article.objects.create(
            title='From my journalist', content='...',
            author=self.journalist, approved=True,
        )
        self.publisher_article = Article.objects.create(
            title='From publisher I follow', content='...',
            author=self.other_journalist,
            publisher=self.other_publisher, approved=True,
        )
        self.other_publisher.journalists.add(self.other_journalist)
        self.unrelated_article = Article.objects.create(
            title='Unrelated', content='...',
            author=self.other_journalist, approved=True,
        )
        self.reader.subscriptions_journalists.add(self.journalist)
        self.reader.subscriptions_publishers.add(self.other_publisher)

    def test_returns_only_articles_from_subscriptions(self):
        self.authenticate(self.reader)
        response = self.client.get('/api/articles/subscribed/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = {a['title'] for a in response.data}
        self.assertEqual(titles, {'From my journalist', 'From publisher I follow'})

    def test_reader_with_no_subscriptions_gets_an_empty_list(self):
        lone_reader = CustomUser.objects.create_user(
            username='reader2', password='pw123456', role=CustomUser.Role.READER,
        )
        self.authenticate(lone_reader)
        response = self.client.get('/api/articles/subscribed/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])


class ArticleCreateTests(AuthenticatedAPITestCase):
    def test_journalist_can_create_an_article(self):
        self.authenticate(self.journalist)
        response = self.client.post(
            '/api/articles/', {'title': 'New piece', 'content': 'Body text'},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        article = Article.objects.get(pk=response.data['id'])
        self.assertEqual(article.author, self.journalist)
        self.assertFalse(article.approved)

    def test_reader_cannot_create_an_article(self):
        self.authenticate(self.reader)
        response = self.client.post(
            '/api/articles/', {'title': 'New piece', 'content': 'Body text'},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_cannot_create_an_article(self):
        self.authenticate(self.editor)
        response = self.client.post(
            '/api/articles/', {'title': 'New piece', 'content': 'Body text'},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_journalist_cannot_post_under_a_publisher_not_affiliated_with(self):
        self.authenticate(self.journalist)
        response = self.client.post('/api/articles/', {
            'title': 'New piece', 'content': 'Body text',
            'publisher': self.other_publisher.pk,
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ArticleUpdateDeleteTests(AuthenticatedAPITestCase):
    def setUp(self):
        self.article = Article.objects.create(
            title='Pending', content='...', author=self.journalist, approved=False,
        )
        self.article_url = f'/api/articles/{self.article.pk}/'

    @patch('news.signals.requests.post')
    def test_editor_can_approve_an_article(self, mock_post):
        self.authenticate(self.editor)
        response = self.client.patch(self.article_url, {'approved': True})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.article.refresh_from_db()
        self.assertTrue(self.article.approved)
        self.assertEqual(self.article.approved_by, self.editor)

    def test_journalist_cannot_approve_their_own_article(self):
        self.authenticate(self.journalist)
        response = self.client.patch(self.article_url, {'approved': True})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_author_can_edit_their_own_unapproved_article(self):
        self.authenticate(self.journalist)
        response = self.client.patch(self.article_url, {'title': 'Edited title'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_a_different_journalist_cannot_edit_someone_elses_article(self):
        self.authenticate(self.other_journalist)
        response = self.client.patch(self.article_url, {'title': 'Hijacked'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_cannot_edit_an_article(self):
        self.authenticate(self.reader)
        response = self.client.patch(self.article_url, {'title': 'Nope'})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_delete_any_article(self):
        self.authenticate(self.editor)
        response = self.client.delete(f'/api/articles/{self.article.pk}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Article.objects.filter(pk=self.article.pk).exists())

    def test_journalist_can_delete_their_own_article(self):
        self.authenticate(self.journalist)
        response = self.client.delete(f'/api/articles/{self.article.pk}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_reader_cannot_delete_an_article(self):
        self.authenticate(self.reader)
        response = self.client.delete(f'/api/articles/{self.article.pk}/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Article.objects.filter(pk=self.article.pk).exists())


class NewsletterAPITests(AuthenticatedAPITestCase):
    def setUp(self):
        self.article = Article.objects.create(
            title='Feature', content='...', author=self.journalist, approved=True,
        )
        self.newsletter = Newsletter.objects.create(
            title='Weekly Roundup', description='...', author=self.journalist,
        )
        self.newsletter.articles.add(self.article)

    def test_any_authenticated_user_can_view_newsletters(self):
        self.authenticate(self.reader)
        response = self.client.get('/api/newsletters/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_journalist_can_create_a_newsletter(self):
        self.authenticate(self.journalist)
        response = self.client.post('/api/newsletters/', {
            'title': 'Another one', 'description': '...', 'articles': [self.article.pk],
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        created = Newsletter.objects.get(pk=response.data['id'])
        self.assertEqual(created.author, self.journalist)

    def test_editor_cannot_create_a_newsletter(self):
        self.authenticate(self.editor)
        response = self.client.post(
            '/api/newsletters/', {'title': 'Nope', 'description': '...'},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reader_cannot_create_a_newsletter(self):
        self.authenticate(self.reader)
        response = self.client.post(
            '/api/newsletters/', {'title': 'Nope', 'description': '...'},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_delete_a_newsletter(self):
        self.authenticate(self.editor)
        response = self.client.delete(f'/api/newsletters/{self.newsletter.pk}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
