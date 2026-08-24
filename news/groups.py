"""Role groups and their permissions - the single source of truth.

The task requires each role to have a matching auth Group carrying the
right model permissions. Both the data migration that seeds those groups
(``news/migrations/0002_create_role_groups.py``) and the ``create_groups``
management command import from here, so the two can never drift apart.

Group membership is derived from ``CustomUser.role``; see
:func:`sync_user_group`, which ``news.signals`` calls on every save.
"""

from django.contrib.auth.models import Group, Permission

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

# Maps a CustomUser.role value to its group name. Keyed by the raw string
# rather than the enum so this module doesn't have to import models (the
# data migration imports it before the app registry is fully ready).
ROLE_TO_GROUP = {
    'reader': 'Reader',
    'editor': 'Editor',
    'journalist': 'Journalist',
}


def sync_groups(group_model=Group, permission_model=Permission):
    """Create the three role groups and (re)assign their permissions.

    Idempotent, so it's safe to run repeatedly. The models are injectable
    so the data migration can pass its historical versions in.
    """
    for group_name, perms in GROUP_PERMISSIONS.items():
        group, _ = group_model.objects.get_or_create(name=group_name)
        permissions = [
            permission_model.objects.get(
                content_type__app_label=app_label, codename=codename,
            )
            for app_label, codename in perms
        ]
        group.permissions.set(permissions)


def sync_user_group(user, group_model=Group):
    """Put ``user`` in the group matching their role, and no other.

    Creates the group (with its permissions) if it's missing, so a user
    can never end up group-less just because the groups hadn't been
    seeded when their account was created - the bug that previously left
    editors unable to open the review queue.
    """
    group_name = ROLE_TO_GROUP.get(user.role)
    if not group_name:
        return
    try:
        group = group_model.objects.get(name=group_name)
    except group_model.DoesNotExist:
        sync_groups()
        group = group_model.objects.get(name=group_name)
    stale = [name for name in ROLE_TO_GROUP.values() if name != group_name]
    user.groups.remove(*group_model.objects.filter(name__in=stale))
    user.groups.add(group)


def sync_all_users(user_model=None):
    """Re-sync every existing user's group to match their role.

    Repairs accounts created before the groups existed, and returns how
    many were re-synced so callers can report it.
    """
    if user_model is None:
        from django.contrib.auth import get_user_model
        user_model = get_user_model()
    users = user_model.objects.all()
    for user in users:
        sync_user_group(user)
    return users.count()
