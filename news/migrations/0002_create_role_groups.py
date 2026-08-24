"""Seed the Reader/Editor/Journalist groups and their permissions.

Previously these existed only if you remembered to run `create_groups`.
An account created before that happened got no group and so no
permissions - which left editors with a 403 on the review queue and no
way to recover, since re-running the command never backfilled existing
users. Doing it in a migration means `migrate` alone is enough.
"""

from django.db import migrations

from news.groups import sync_all_users, sync_groups


def create_role_groups(apps, schema_editor):
    # Permissions are normally created by a post_migrate signal that
    # hasn't fired yet, so create them up front. Uses the real app
    # registry rather than the migration's historical one, which has no
    # models_module for create_permissions() to walk.
    from django.apps import apps as global_apps
    from django.contrib.auth.management import create_permissions

    create_permissions(global_apps.get_app_config('news'), verbosity=0)

    sync_groups()
    sync_all_users(apps.get_model('news', 'CustomUser'))


def noop_reverse(apps, schema_editor):
    """Leave the groups in place - other data may reference them."""


class Migration(migrations.Migration):

    dependencies = [
        ('news', '0001_initial'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(create_role_groups, noop_reverse),
    ]
