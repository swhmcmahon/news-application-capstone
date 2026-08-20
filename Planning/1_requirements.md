# Requirements

## Functional requirements

1. A visitor can register as a **Reader**, **Journalist**, or **Editor**.
   Staff can still promote/demote a user's role via `/admin/` if needed,
   but self-service registration is open to all three roles so the full
   workflow (including article review/approval) can be exercised without
   admin access.
2. A **Journalist** can write an article, optionally under one of the
   Publishers they're affiliated with. New articles start unapproved.
   Journalists can edit/delete their own articles; Editors can edit/
   delete any article, through both the web UI and the REST API.
3. An **Editor** can see every unapproved article in a review queue and
   approve it.
4. Approving an article:
   - emails everyone subscribed to that journalist or (if set) that
     publisher;
   - logs the article to this project's own `/api/approved/` endpoint via
     an HTTP POST, standing in for an external syndication feed.
5. A **Reader** can subscribe to publishers and/or individual journalists,
   and view a personalised feed of approved articles from those
   subscriptions, alongside the full list of all approved articles.
6. A **Journalist** can create a **Newsletter** - a curated collection of
   already-approved articles. Journalists (their own) and Editors (any)
   can edit or delete one; Readers can only view them - matching the
   group permissions table (Editor has no `add_newsletter` permission).
7. A third-party client can authenticate with the REST API (JWT) and:
   - list all approved articles;
   - list approved articles from a reader's subscriptions;
   - retrieve/create/update/delete individual articles, gated by role
     (journalists create/edit their own, editors edit/delete anything,
     readers are read-only).

## Non-functional requirements

- **Access control**: every view and API endpoint enforces
  role-appropriate permissions, not just UI hiding - see
  [3_security_and_access.md](3_security_and_access.md).
- **Data integrity**: the schema is normalised (see
  [2_design_and_normalization.md](2_design_and_normalization.md)) and a
  journalist can only post under a publisher they're actually affiliated
  with (enforced in `Article.clean()` and `ArticleSerializer`).
- **Resilience**: a failure emailing subscribers or reaching
  `/api/approved/` is logged, not raised - an editor's approval action
  must never fail because of a downstream integration hiccup
  (`news/signals.py`).
- **Testability**: the approval side-effects (email, outbound POST) are
  designed around Django's/DRF's test clients and `unittest.mock`, so the
  full approval flow can be asserted without a live SMTP server or a
  second running process.
- **Portability**: the project runs on SQLite for local development/CI
  (`USE_SQLITE=1`) and MariaDB for the graded deployment, via the same
  settings file.
- **Code quality**: PEP 8, docstrings/comments only where the *why* isn't
  obvious from the code, small single-purpose functions/views.
