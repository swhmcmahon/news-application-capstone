# Security & access control

## Groups and permissions (web app)

`create_groups` creates three `django.contrib.auth` Groups and assigns
Django's auto-generated model permissions:

| Group      | Article permissions                         | Newsletter permissions                       |
|------------|----------------------------------------------|-----------------------------------------------|
| Reader     | view                                          | view                                           |
| Editor     | view, change, delete                          | view, change, delete                           |
| Journalist | add, view, change, delete                     | add, view, change, delete                      |

The groups are seeded by a data migration
(`news/migrations/0002_create_role_groups.py`), so a plain `migrate` is
enough - they can't be missing just because a setup command was skipped.
`news/groups.py` holds the single definition of which permissions each
group gets; the migration and the `create_groups` command both import it,
so the two can't drift apart.

`news/signals.py::sync_role_group` keeps a `CustomUser`'s group in sync
with their `role` field on every save, so group membership can never
drift from what the role says. If the group is somehow missing it is
recreated rather than skipped, and `create_groups` re-syncs every
existing user - so an account can't be left permanently without
permissions because it was created before the groups existed.

## Who can review and approve

The task asks for the review queue to be reachable by "users with an
Editor role **or** assigned to the Editor group", so
`news/views.py::has_editor_access` accepts either (plus superusers, who
Django already grants every permission).

It deliberately does **not** gate on the `news.change_article`
permission. Journalists hold that permission too - they can edit their
own articles - so a permission-based check would have let a journalist
open the queue and read everyone else's unpublished drafts. Checking for
"is an editor" is both narrower and closer to what the task describes.

Model-level permissions say *what kind of thing* a role can do; they
don't know about *ownership* (e.g. "a journalist may only edit their own
article"). Those object-level rules are enforced explicitly in the
views/permission classes (`@permission_required` + a `request.user.is_editor()`
check in `news/views.py`; `ArticlePermission`/`NewsletterPermission` in
`news/permissions.py` for the API).

## REST API

- **Authentication**: JWT via `djangorestframework-simplejwt`
  (`POST /api/token/` to obtain, `POST /api/token/refresh/` to refresh).
  Every endpoint requires a valid access token except `POST /api/approved/`
  (see below).
- **Authorization**: `ArticlePermission`
  - `POST` (create) - journalists only.
  - `PUT`/`PATCH`/`DELETE` - editors (any article) or the journalist who
    wrote it (their own article only).
  - Setting `approved=True` is additionally blocked in
    `ArticleSerializer.validate()` unless the requester is an editor,
    regardless of who owns the article - this is a field-level rule, not
    an object-level one, so it lives in the serializer rather than the
    permission class.
  - `GET` (list) - everyone authenticated, but only approved articles.
  - `GET` (retrieve) - the approved article is visible to anyone
    authenticated; an unapproved one only to its author, an editor, or
    staff.
- **Authorization**: `NewsletterPermission`
  - `POST` (create) - journalists only, matching the group permissions
    table above (Editor has no `add_newsletter` permission).
  - `PUT`/`PATCH`/`DELETE` - editors (any newsletter) or the journalist
    who wrote it (their own newsletter only).
  - `GET` - everyone authenticated.
- `/api/approved/`'s `POST` is intentionally `AllowAny`: it's the
  endpoint our own server calls (via `requests`, from `news/signals.py`)
  to simulate syndicating an approved article externally. It never
  exposes anything that isn't already public once the article is
  approved, and requiring the running server to authenticate against
  itself would add complexity without a real security benefit here. `GET`
  still requires authentication.

## Defensive coding

- `Article.clean()` / `ArticleSerializer.validate_publisher()` reject an
  article whose author isn't actually affiliated with the chosen
  publisher.
- `news/signals.py` wraps the subscriber email and the outbound API POST
  each in their own `try`/`except`, logging failures instead of raising -
  an editor's approval action must succeed even if the mail server or
  the API endpoint is temporarily unreachable.
- Forms (`RegisterForm`, `ArticleForm`, `NewsletterForm`) rely on
  Django's built-in field validation (uniqueness, password rules,
  required fields) rather than re-implementing it.
