# Data design & normalization

## Entities and relationships

```
CustomUser (role: reader | journalist | editor)
  |--- M2M ---> Publisher.subscriptions_publishers   (readers only)
  |--- M2M ---> CustomUser.subscriptions_journalists  (readers -> journalists only)

Publisher
  |--- M2M ---> CustomUser (editors)
  |--- M2M ---> CustomUser (journalists)
  |--- 1:N  ---> Article (publisher, nullable)

Article
  |--- N:1  ---> CustomUser (author, a journalist)
  |--- N:1  ---> Publisher (publisher, nullable - null means independent)
  |--- N:1  ---> CustomUser (approved_by, an editor, nullable)
  |--- M2M  <--- Newsletter.articles

Newsletter
  |--- N:1  ---> CustomUser (author)
  |--- M2M  ---> Article

ApprovedArticleLog
  |--- N:1  ---> Article
```

## Normalization

- **1NF**: every field holds a single atomic value; the only
  multi-valued relationships (a reader's subscriptions, a publisher's
  editors/journalists, a newsletter's articles) are modelled as
  many-to-many join tables, not repeated/comma-packed columns.
- **2NF**: `CustomUser` carries a single role rather than separate
  reader/journalist/editor tables sharing a compound key, so there are no
  partial dependencies on part of a composite key.
- **3NF**: derived data is never stored redundantly - e.g. an article's
  publisher name isn't duplicated onto `Newsletter`; the API serializer
  looks it up through the `publisher` foreign key
  (`ArticleSerializer.publisher_name`) instead.
- Role-dependent fields that don't apply to a given user (a journalist's
  reader-only subscriptions, or vice versa) can't literally be `NULL` on
  a many-to-many field, so `CustomUser.save()` clears them to their
  empty-set equivalent whenever the role no longer supports them - see
  `news/models.py`.

## Key design decisions

- **Article.author vs Article.publisher**: `author` (a journalist) is
  always required - every article is written by somebody. `publisher` is
  optional: set, it's that publication's content; unset, it's the
  journalist's independent article. `Article.clean()` and
  `ArticleSerializer.validate_publisher()` both enforce that the author
  must actually be affiliated with the chosen publisher, so this can't
  be spoofed from a form or the API.
- **Editors self-register like any other role**: `RegisterForm` offers
  Reader, Journalist, and Editor. Editors still hold approval authority
  over other people's work, but that authority is enforced by the
  permissions in [3_security_and_access.md](3_security_and_access.md),
  not by gating who can pick the role at signup - staff can still
  promote/demote roles via `/admin/` when needed.
- **Approval is a signal, not inline view logic** (Option 1 from the
  task): a `pre_save`/`post_save` pair on `Article` detects the
  `approved` False -> True transition and fires a custom
  `article_approved` signal, decoupling "how was this article saved"
  from "what happens when it's approved" - the same notification logic
  fires whether the save came from the Django view, the DRF API, the
  admin site, or a script.
