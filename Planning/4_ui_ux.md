# UI/UX layout

A single shared `base.html` with a top nav bar that changes per role,
so users only ever see actions they're allowed to take:

| Nav item        | Reader | Journalist | Editor |
|------------------|:------:|:----------:|:------:|
| All articles     | Y      | Y          | Y      |
| My feed          | Y      | -          | -      |
| Newsletters      | Y      | Y          | Y      |
| Write article     | -      | Y          | -      |
| New newsletter    | -      | Y          | -      |
| Review queue      | -      | -          | Y      |
| Subscriptions     | Y      | -          | -      |

Pages:

- **Home** (`/`) - every approved article, newest first.
- **My feed** (`/my-feed/`) - approved articles filtered to a reader's
  subscribed publishers/journalists; empty state explains how to fix it
  (link to Subscriptions).
- **Article detail** (`/articles/<id>/`) - full text; visible to anyone
  once approved, or to the author/an editor beforehand so a journalist
  can proofread their own draft. Shows Edit/Delete links to the article's
  author or any editor.
- **Write/edit article** (`/articles/new/`, `/articles/<id>/edit/`) - the
  publisher dropdown is scoped to the journalist's own affiliations, so
  they can't accidentally (or deliberately) post under a publication
  they don't belong to.
- **Review queue** (`/review/`, editors only) - every unapproved article
  with a one-click "Approve & publish" button.
- **Newsletters** (`/newsletters/`) - list + detail + create (journalists
  only) + edit/delete (the journalist author, or any editor).
- **Subscriptions** (`/subscriptions/`, readers only) - checkbox list of
  publishers and journalists, current subscriptions pre-checked.

Empty states (`No approved articles yet.`, `Nothing here yet - subscribe
to a publisher...`) are written to tell the user what to do next rather
than leaving a blank page. Flash messages (Django's `messages` framework)
confirm actions like "Article submitted for editorial review." or
"\"<title>\" approved and published."
