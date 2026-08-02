# API design

Base path: `/api/`. All endpoints (except the two noted) require
`Authorization: Bearer <access token>`.

| Method | Path                        | Who                          | Notes |
|--------|------------------------------|-------------------------------|-------|
| POST   | `/api/token/`                 | anyone                        | obtain access + refresh JWT |
| POST   | `/api/token/refresh/`         | anyone with a refresh token   | rotate an access token |
| GET    | `/api/articles/`              | any authenticated user        | approved articles only |
| GET    | `/api/articles/subscribed/`   | any authenticated user        | approved articles from *my* subscriptions |
| GET    | `/api/articles/<id>/`         | any authenticated user        | approved, or the author/an editor for a draft |
| POST   | `/api/articles/`               | journalists                   | `author` is always `request.user`, never trusted from the body |
| PUT/PATCH | `/api/articles/<id>/`       | the author (own article), or any editor | approving (`approved: true`) requires an editor |
| DELETE | `/api/articles/<id>/`         | the author (own article), or any editor | |
| GET    | `/api/publishers/`             | any authenticated user        | read-only |
| GET/POST | `/api/newsletters/`          | GET: anyone; POST: journalists/editors | `author` is `request.user` |
| PUT/PATCH/DELETE | `/api/newsletters/<id>/` | the author, or any editor | |
| GET    | `/api/approved/`               | any authenticated user        | log of articles reported as approved |
| POST   | `/api/approved/`               | anyone (see [3_security_and_access.md](3_security_and_access.md)) | called by our own approval signal |

Serializers (`news/serializers.py`) exist for all four models the task
asks for - `Article`, `CustomUser` (as `UserSerializer`), `Newsletter`,
`Publisher` - each exposing only the fields a third-party client
actually needs (e.g. `UserSerializer` never exposes the password hash or
subscription lists).
