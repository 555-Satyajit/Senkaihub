# Backend Structure Reference (Django + Django Ninja)

Contents: full tree, layer responsibilities, vault and vote rules, tasks, testing, uploads.

## Full tree

```text
backend/
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── local.py
│   │   └── production.py
│   ├── urls.py
│   ├── api.py                        # the single NinjaAPI instance, routers mounted here
│   ├── asgi.py
│   └── celery.py
│
├── apps/
│   ├── users/
│   ├── clans/
│   ├── vaults/
│   ├── tracker/                      # AniList sync, watch/read progress
│   ├── wars/                         # rounds, entries, voting, scoring
│   ├── hall_of_fame/
│   ├── feed/                         # posts, comments, reactions
│   ├── chat/
│   ├── moderation/                   # reports, bans, review queue
│   └── media/                        # presigned uploads, verification, thumbnails
│
├── common/
│   ├── errors.py                     # standard error format and exception handlers
│   ├── pagination.py
│   ├── sanitize.py                   # nh3 wrapper
│   └── permissions.py                # shared permission helpers
│
├── tests/                            # cross-app tests (end-to-end flows)
└── manage.py
```

## One app

```text
apps/vaults/
├── models.py          # tables and invariants only
├── schemas.py         # Ninja input/output schemas (Pydantic)
├── selectors.py       # READ queries, no side effects
├── services.py        # ALL business rules and writes
├── permissions.py     # access rules (vault unlock, clan membership checks)
├── api.py             # thin endpoints
├── tasks.py           # Celery tasks calling services
├── admin.py
├── migrations/
└── tests/
    ├── test_services.py
    ├── test_permissions.py
    └── test_api.py
```

## Layer responsibilities

| File | May do | Must not do |
|---|---|---|
| `models.py` | Fields, constraints, simple properties | Business rules, external calls |
| `selectors.py` | ORM reads, joins, annotations, filtering | Writes, side effects |
| `services.py` | Business rules, transactions, writes, calling other services | Return HTTP types, read request objects |
| `permissions.py` | Decide whether a user may do or see something | Mutate data |
| `api.py` | Auth, input validation, call one service or selector, return a schema | Contain rules, loops over business logic, direct ORM queries beyond trivial gets |
| `tasks.py` | Call services, retry, schedule | Contain rules themselves |

## Vault rule (headline feature)

The server decides what a user may see. A locked response contains **no protected content**.

- `permissions.can_view_vault_thread(user, thread)` compares the user's synced progress with the thread's minimum episode.
- The vault endpoint returns one of two schemas:
  - unlocked: thread plus comments
  - locked: only `anime_title`, `required_episode`, `user_episode`, and a `locked` marker
- The same check protects every endpoint that could leak vault content: comments, search, notifications, feed, share cards, and chat previews.
- Test it: a locked user must get no comment text from any endpoint.

## Voting and wars

- Votes are written only through `wars.services.cast_vote`.
- That service enforces: round is open, voter is not voting for their own clan, one vote per entry per user, account-age and activity thresholds, rate limits.
- Scores are computed server-side. User-supplied scores are never trusted.
- Every vote and moderator action is recorded (history table or `django-simple-history`).
- Winners are determined by a service called from a scheduled task, not inside an endpoint.

## Uploads

1. Client asks `media` app for an upload slot: type and size are validated, a pre-signed R2 URL is returned with size and content-type limits.
2. Client uploads directly to R2 (Uppy).
3. Client confirms. A Celery task verifies the object, checks type and dimensions, generates thumbnails and the Blurhash, then marks the media usable.
4. Posts may reference only verified media.

## Sanitizing

All user HTML passes through `common/sanitize.py` (a thin `nh3` wrapper) inside the service that saves it. Never trust the frontend sanitization alone.

## Errors

All endpoints return one error shape (code, message, optional field errors). Register handlers in `common/errors.py`. The frontend relies on this shape.

## Celery tasks

- Tasks are thin: load ids, call a service, handle retries.
- Tasks must be idempotent. Running a war-closing task twice must not double-award points.
- Scheduled jobs are defined with `django-celery-beat` and monitored with Healthchecks.

## OpenAPI

Expose the Ninja OpenAPI JSON. The frontend generates `schema.d.ts` from it. Changing a schema is a contract change: regenerate the frontend types in the same change.

## Testing minimums

- `services.py`: every rule has a test, especially vault access, vote validation, scoring, and war closing.
- `permissions.py`: allowed and denied cases.
- `api.py`: at least one happy path and one forbidden path per endpoint.
- Use `pytest` and `pytest-django`. Prefer factories over fixtures with hidden state.
