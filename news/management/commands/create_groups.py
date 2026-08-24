from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from news.groups import GROUP_PERMISSIONS, sync_all_users, sync_groups


class Command(BaseCommand):
    help = (
        'Creates the Reader, Editor and Journalist groups with their '
        'default permissions, and re-syncs every user into the group '
        'matching their role.'
    )

    def handle(self, *args, **options):
        sync_groups()
        for group_name in GROUP_PERMISSIONS:
            group = Group.objects.get(name=group_name)
            self.stdout.write(self.style.SUCCESS(
                f'{group_name} group: {group.permissions.count()} permissions.'
            ))

        # Repairs accounts created before the groups existed.
        synced = sync_all_users()
        self.stdout.write(self.style.SUCCESS(
            f'Re-synced {synced} user(s) into their role group.'
        ))
