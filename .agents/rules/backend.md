---
trigger: glob
globs: "backend/**/*.py, backend/**/*.html"
description: "SenkaiHub backend rules: Django Ninja layering, errors, concurrency, caching, Celery"
---

# Backend rules (Django + Django Ninja + PostgreSQL + Valkey + Celery)

Full architecture: skill `senkaihub-code-standards` (read `references/backend-structure.md` only when you need detail).

## Layers
- `models.py` shape + invariants · `selectors.py` reads · `services.py` all rules and writes · `api.py` thin (validate → one service/selector → schema) · `tasks.py` calls services only.
- Services raise `common.errors.RuleViolation`, never `ninja.errors.HttpError`.
- No circular imports between `selectors.py` and `services.py`; shared helpers go in a separate module.
- Before writing a helper, search for an existing one (e.g. `apps/media/images.py` limits, `apps/media/storage.py` `key_from_public_url`).

## Correctness
- Counters: `F()` expressions or `select_for_update()` inside `transaction.atomic()`. `get_or_create` races raise `IntegrityError`; handle them.
- Every mutation of user content checks ownership (`author=user`) and visibility (private/deleted parents).
- Cache keys for data that differs per viewer must include the viewer id (or cache only the viewer-independent part).
- Never trust `X-Forwarded-For` directly; rate-limit unauthenticated write endpoints.
- URL checks use parsed host comparison, not `startswith`.
- Images: enforce format allowlist and `MAX_PIXELS` before decoding fully.

## Celery
- Add periodic tasks to `CELERY_BEAT_SCHEDULE` in `config/settings/base.py`. Never assign `app.conf.beat_schedule` in `config/celery.py` (it wipes the settings schedule).
- A task processing a batch must not lose the batch when one item fails.

## Style (ruff, line length 100, enforced in CI)
- Imports at top of file, sorted; `X | None` not `Optional[X]`; every model has `__str__`.
- Run `ruff check --fix . && ruff format .` in `backend/` after editing.

## Migrations and tests
- One migration per app per PR for new, unreleased models (squash before shipping).
- Every service rule gets a test in `apps/<app>/tests/`, including the "not owner" and "not found" paths.
- Never define two functions or test classes with the same name in one module (later one silently wins).
