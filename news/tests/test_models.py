from django.core.management import call_command
from django.test import TestCase

from news.models import CustomUser, Publisher


class RoleGroupSyncTests(TestCase):
    """A user's group membership should always match their `role` field."""

    @classmethod
    def setUpTestData(cls):
        call_command('create_groups')

    def test_new_reader_is_added_to_reader_group(self):
        user = CustomUser.objects.create_user(
            username='r1', password='pw', role=CustomUser.Role.READER,
        )
        self.assertTrue(user.groups.filter(name='Reader').exists())
        self.assertFalse(user.groups.filter(name='Journalist').exists())

    def test_new_journalist_is_added_to_journalist_group(self):
        user = CustomUser.objects.create_user(
            username='j1', password='pw', role=CustomUser.Role.JOURNALIST,
        )
        self.assertTrue(user.groups.filter(name='Journalist').exists())

    def test_changing_role_moves_user_between_groups(self):
        user = CustomUser.objects.create_user(
            username='u1', password='pw', role=CustomUser.Role.READER,
        )
        self.assertTrue(user.groups.filter(name='Reader').exists())

        user.role = CustomUser.Role.EDITOR
        user.save()

        self.assertFalse(user.groups.filter(name='Reader').exists())
        self.assertTrue(user.groups.filter(name='Editor').exists())


class SubscriptionClearingTests(TestCase):
    """
    Reader-only subscription fields have no meaning for a journalist/editor.
    Since M2M fields can't literally be None, switching a reader's role
    away from Reader should clear them to the empty-set equivalent.
    """

    def test_promoting_a_reader_clears_their_subscriptions(self):
        publisher = Publisher.objects.create(name='Daily Times')
        reader = CustomUser.objects.create_user(
            username='r2', password='pw', role=CustomUser.Role.READER,
        )
        reader.subscriptions_publishers.add(publisher)
        self.assertEqual(reader.subscriptions_publishers.count(), 1)

        reader.role = CustomUser.Role.JOURNALIST
        reader.save()

        self.assertEqual(reader.subscriptions_publishers.count(), 0)

    def test_reader_keeps_their_subscriptions(self):
        publisher = Publisher.objects.create(name='Weekly News')
        reader = CustomUser.objects.create_user(
            username='r3', password='pw', role=CustomUser.Role.READER,
        )
        reader.subscriptions_publishers.add(publisher)

        reader.email = 'r3@example.com'
        reader.save()

        self.assertEqual(reader.subscriptions_publishers.count(), 1)
