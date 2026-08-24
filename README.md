# NewsApp — Capstone Project: News Application

A Django + Django REST Framework news platform: journalists write
articles (independently or under a publisher), editors review and
approve them, and readers subscribe to publishers/journalists to get a
personalised feed. Approving an article emails subscribers and logs it
to this project's own `/api/approved/` endpoint via a Django signal
(see [Planning/2_design_and_normalization.md](Planning/2_design_and_normalization.md)).

Design write-up: see the [`Planning/`](Planning) folder for functional/
non-functional requirements, data-model normalization, access control,
UI/UX layout and the REST API design.

## Setup

The steps below assume a fresh machine and are copy-and-paste friendly.

### 1. Clone the repository

```bash
git clone <your repo link here>
cd NewsApp
```

(The folder created by `git clone` has the same name as the repository -
replace `NewsApp` above with your repo's actual name if it differs.)

### 2. Create and activate a virtual environment

This creates a `venv/` folder inside the project folder you just `cd`'d
into.

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

`mysqlclient` (the MariaDB driver, in `requirements.txt`) needs
MariaDB's dev headers to build. On macOS: `brew install mariadb
pkg-config` first. If you just want to try the app without those, see
the SQLite fallback in the next step - `pip install` the rest of
`requirements.txt` without `mysqlclient` and it'll still run.

### 4. Configure the database

This project is configured for **MariaDB** by default (as required by
the task). Set these environment variables to match your server:

```bash
export DB_NAME=news_db
export DB_USER=your_username
export DB_PASSWORD=your_password
export DB_HOST=localhost
export DB_PORT=3306
```

Then, create the database once, e.g. from the `mysql`/`mariadb` shell:

```sql
CREATE DATABASE news_db CHARACTER SET utf8mb4;
```

If you just want to try the app out without a MariaDB server running,
set `USE_SQLITE=1` instead and skip the two steps above - it will fall
back to SQLite automatically (`./run_dev.sh` does this for local
smoke-testing).

### 5. Run migrations and set up roles

```bash
python3 manage.py migrate
python3 manage.py createsuperuser    # for /admin/ - see "Publishers" below for why you need this
```

`migrate` also seeds the Reader/Editor/Journalist groups and their
permissions (`news/migrations/0002_create_role_groups.py`), so there's no
separate step to remember. If you ever need to re-apply them by hand -
say after editing group permissions - there's still a command, which is
idempotent and also re-syncs every existing user into the group matching
their role:

```bash
python3 manage.py create_groups
```

### 6. Run the server

```bash
python3 manage.py runserver
```

Then visit `http://127.0.0.1:8000/` and register as a **Reader**,
**Journalist**, or **Editor** - see
[Planning/2_design_and_normalization.md](Planning/2_design_and_normalization.md)
for how role-based permissions are enforced regardless of how the role
was assigned.

### Trying the full workflow

To exercise the whole editorial cycle, register three accounts (one of
each role), then:

1. As the **Journalist**, click *Write article* and submit one. New
   articles start unapproved and aren't publicly visible yet.
2. As the **Editor**, open *Review queue* and click *Approve & publish*.
   That fires the approval signal: subscribers are emailed (printed to
   the `runserver` terminal by the console backend) and the article is
   POSTed to `/api/approved/`.
3. As the **Reader**, the article now appears under *All articles*. Visit
   *Subscriptions*, subscribe to that journalist or publisher, and it
   shows up in *My feed* too.
4. Back as the **Journalist**, open the article and click *Edit* or
   *Delete*. Editors can edit/delete any article; journalists only their
   own.

## Publishers: assigning editors and journalists

Creating a **Publisher** and deciding which Editors/Journalists belong
to it is an admin-only action - the task only requires the *model* to
support a publisher having multiple editors and journalists
(`Publisher.editors` / `Publisher.journalists`, both `ManyToManyField`),
not a self-service page for it, so this is deliberately done through
Django's built-in admin rather than a custom view. This is also why
step 5 above has you run `createsuperuser`, even if you don't otherwise
need `/admin/`.

To set a publisher up:

1. Register the accounts you want to assign first (see step 6 above) -
   pick **Journalist** or **Editor** as their role. The admin widgets in
   the next step only list users who already have the matching role.
2. Log in at `http://127.0.0.1:8000/admin/` with the superuser you
   created in step 5.
3. Under **News**, click **Publishers -> Add publisher**.
4. Give it a name/description, then use the **Editors** and
   **Journalists** filter boxes to move the relevant users from
   "Available" to "Chosen".
5. Save. Those journalists can now select this publisher when writing
   an article (`news/forms.py::ArticleForm` restricts the publisher
   dropdown to a journalist's own affiliated publishers), and those
   editors can review/approve articles project-wide (editorial
   authority isn't scoped per-publisher - see
   [Planning/3_security_and_access.md](Planning/3_security_and_access.md)).

You can also promote/demote a user's `role` field from
`/admin/` -> **Custom users**, which re-syncs their group membership
automatically (`news/signals.py::sync_role_group`).

## Email

`EMAIL_BACKEND` is set to the console backend, so approval-notification
emails print straight to the terminal running `runserver` instead of
requiring a real mail account. Swap in the SMTP backend (see the
commented-out guidance in `NewsApp/settings.py`) and load real
credentials from the environment to send actual emails.

## Docker

The image runs against SQLite (self-contained, no separate database
service required):

```bash
docker build -t newsapp .
docker run -p 8000:8000 newsapp
```

Then visit `http://localhost:8000/`. The container applies migrations
and seeds the Reader/Editor/Journalist groups on startup, so it's ready
to use immediately - create a superuser in a second terminal if you
need `/admin/` access:

```bash
docker exec -it <container_id> python manage.py createsuperuser
```

## Documentation

API reference generated from the project's docstrings lives in
[`docs/build/html/index.html`](docs/build/html/index.html) - open it
directly in a browser, no build step required. To regenerate it after
changing docstrings:

```bash
source venv/bin/activate
pip install sphinx
USE_SQLITE=1 python -m sphinx -b html docs/source docs/build/html
```

## Running the tests

```bash
USE_SQLITE=1 python manage.py test news
```

71 tests across `news/tests/`:

- `test_models.py` - role → group syncing, subscription clearing.
- `test_signals.py` - the approval signal (email + `/api/approved/`
  POST), with `requests.post`/the mail backend mocked so nothing touches
  the network, including the failure paths.
- `test_api.py` - the REST API: auth, per-role CRUD permissions, the
  subscribed-articles filter, newsletters.
- `test_views.py` - the server-rendered views: who can reach the review
  queue and approve, article/newsletter edit and delete, subscriptions,
  plus an end-to-end write → approve → read → edit walkthrough.

Both success and failure cases are covered per the task's testing
requirements.

## Code style

The project follows Django's coding style, which allows up to 88
characters per line (an explicit exception to PEP 8's 79). `setup.cfg`
configures that limit, and the project is clean under:

```bash
pip install flake8
flake8
```

## Project layout

```
NewsApp/               Django project settings/urls
news/                   the app: models, views, forms, admin, signals,
                        serializers, API views/permissions, tests/
news/groups.py          role groups + their permissions, and the helpers
                        that keep each user in the group matching their
                        role (shared by the migration and create_groups)
news/templates/news/    this app's HTML templates (kept inside the app,
                        per Django's separation-of-concerns convention -
                        only base.html lives outside it)
templates/base.html     the one project-wide template every page
                        extends (layout/nav shared across the app)
Planning/               design write-up (requirements, ERD/normalization,
                        security, UI/UX, API design)
docs/                   Sphinx source (docs/source) and built HTML docs
                        (docs/build/html)
Dockerfile              self-contained (SQLite) container image
requirements.txt
setup.cfg               flake8 config (Django's 88-character line limit)
run_dev.sh              convenience script: runs the dev server on SQLite
```

## Environment variables / secrets

No secrets are committed to this repo - `DB_PASSWORD` and friends are
read from the environment (see **Database** above) and `.env` is
git-ignored. Acquire your own MariaDB credentials and export them
yourself; don't commit them.
