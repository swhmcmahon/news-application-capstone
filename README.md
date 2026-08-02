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

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

`mysqlclient` (the MariaDB driver) needs MariaDB's dev headers to build.
On macOS: `brew install mariadb pkg-config` first. If you just want to
try the app without those, see the SQLite fallback below - `pip install`
the rest of `requirements.txt` without `mysqlclient` and it'll still run.

## Database

This project is configured for **MariaDB** by default (as required by
the task). Set these environment variables to match your server:

```bash
export DB_NAME=news_db
export DB_USER=your_username
export DB_PASSWORD=your_password
export DB_HOST=localhost
export DB_PORT=3306
```

Create the database once, e.g.:

```sql
CREATE DATABASE news_db CHARACTER SET utf8mb4;
```

If you just want to try the app out without a MariaDB server running,
set `USE_SQLITE=1` instead and it will fall back to SQLite automatically
(`./run_dev.sh` does this for local smoke-testing).

## First-time setup

```bash
python3 manage.py makemigrations
python3 manage.py migrate
python3 manage.py create_groups      # creates the Reader/Editor/Journalist groups + permissions
python3 manage.py createsuperuser    # for /admin/ - use this to promote a user to Editor
python3 manage.py runserver
```

Then visit `http://127.0.0.1:8000/`. Register as a **Reader** or
**Journalist**; promote a user to **Editor** from `/admin/` (editors
carry approval authority, so that role isn't self-service - see
[Planning/2_design_and_normalization.md](Planning/2_design_and_normalization.md)).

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

37 tests across `news/tests/`: model behaviour (role → group syncing,
subscription clearing), the approval signal (email + `/api/approved/`
POST, with `requests.post`/the mail backend mocked so nothing touches
the network), and the REST API (auth, per-role CRUD permissions,
the subscribed-articles filter, newsletters) - including both success
and failure cases per the task's testing requirements.

## Project layout

```
NewsApp/            Django project settings/urls
news/                the app: models, views, forms, admin, signals,
                      serializers, API views/permissions, tests/
templates/            all HTML templates (base.html + templates/news/)
Planning/             design write-up (requirements, ERD/normalization,
                      security, UI/UX, API design)
docs/                 Sphinx source (docs/source) and built HTML docs
                      (docs/build/html)
Dockerfile             self-contained (SQLite) container image
requirements.txt
run_dev.sh             convenience script: runs the dev server on SQLite
```

## Environment variables / secrets

No secrets are committed to this repo - `DB_PASSWORD` and friends are
read from the environment (see **Database** above) and `.env` is
git-ignored. Acquire your own MariaDB credentials and export them
yourself; don't commit them.
