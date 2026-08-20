from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

# Maps each role's group name to the (app_label, codename) permissions it
# needs on the Article and Newsletter models.
GROUP_PERMISSIONS = {
    'Reader': [
        ('news', 'view_article'),
        ('news', 'view_newsletter'),
    ],
    'Editor': [
        ('news', 'view_article'),
        ('news', 'change_article'),
        ('news', 'delete_article'),
        ('news', 'view_newsletter'),
        ('news', 'change_newsletter'),
        ('news', 'delete_newsletter'),
    ],
    'Journalist': [
        ('news', 'add_article'),
        ('news', 'view_article'),
        ('news', 'change_article'),
        ('news', 'delete_article'),
        ('news', 'add_newsletter'),
        ('news', 'view_newsletter'),
        ('news', 'change_newsletter'),
        ('news', 'delete_newsletter'),
    ],
}


class Command(BaseCommand):
    help = (
        'Creates the Reader, Editor and Journalist groups with their '
        'default permissions.'
    )

    def handle(self, *args, **options):
        for group_name, perms in GROUP_PERMISSIONS.items():
            group, _ = Group.objects.get_or_create(name=group_name)
            permissions = [
                Permission.objects.get(
                    content_type__app_label=app_label, codename=codename,
                )
                for app_label, codename in perms
            ]
            group.permissions.set(permissions)
            self.stdout.write(self.style.SUCCESS(
                f'{group_name} group: {group.permissions.count()} permissions.'
            ))
