# storeapi — Completion & Production-Readiness Design

**Date:** 2026-06-25
**Status:** Approved design, pending implementation plan

## Goal

Complete the `storeapi` FastAPI project by implementing the remaining course
syllabus features, fix existing bugs, and make the repository safe to publish
publicly and deploy for free. Approach is **hybrid**: real integrations for
Backblaze B2, Mailgun, Sentry, and Render (all free tiers); DeepAI image
generation is coded against the real API but mocked in tests so CI passes
without a paid key.

## Current State (as built)

- **Implemented:** posts, comments, likes (with sorting), user registration,
  password hashing (passlib/bcrypt), JWT login, JWT email-confirmation token
  logic, structured logging with correlation IDs and email obfuscation,
  async DB via `databases` + SQLAlchemy Core, pytest suite with async client
  fixtures.
- **Mailgun email helper** exists in `app/tasks.py` but is never called.

## Bugs to Fix (Foundation)

1. **Registration never sends the confirmation email.** `app/routers/user.py`
   `register` builds a `confirmation_url` but never calls
   `send_user_registeration_email`. **Primary bug.**
2. **`SECRET_KEY` hardcoded** in `app/security.py:13`. Must come from config —
   it would otherwise be committed to a public repo.
3. **`config.py` missing fields** that code already uses (`MAILGUN_DOMAIN`,
   `MAILGUN_API_KEY`) plus new ones (`SECRET_KEY`, `B2_*`, `DEEPAI_API_KEY`,
   `SENTRY_DSN`). Currently `app/tasks.py` references `config.MAILGUN_*` which
   would `AttributeError` at runtime.
4. **`requirements.txt` typo:** `sqlaLchemy` → `sqlalchemy`.
5. **`database.py` hardcodes** `connect_args={"check_same_thread": False}`,
   which is SQLite-only and breaks on PostgreSQL in production. Apply only for
   SQLite URLs.
6. **`config.py` debug `print()` statements** (lines 49-50) should be removed
   or converted to logging.

## Feature Areas

### 1. Config & secrets foundation

- Add to `GlobalConfig`: `SECRET_KEY: str`, `MAILGUN_API_KEY`,
  `MAILGUN_DOMAIN`, `B2_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME`,
  `DEEPAI_API_KEY: Optional[str]`, `SENTRY_DSN: Optional[str]`. All optional
  with sane defaults so tests/imports never crash; required ones validated at
  use-site.
- `app/security.py` reads `SECRET_KEY` and `ALGORITHM` from `config`.
- Commit `.env.example` with every key blank/placeholder. `.env` stays
  gitignored.
- Remove debug prints.

### 2. Confirmation email on registration

- `register` endpoint gains `background_tasks: BackgroundTasks` param.
- After inserting the user, schedule
  `background_tasks.add_task(send_user_registeration_email, user.email, confirmation_url)`.
- Response unchanged (still returns `confirmation_url` for the existing test).
- Existing `mock_httpx_client` autouse fixture already intercepts the send.

### 3. File uploads → Backblaze B2

- **`app/libs/b2.py`**: wraps `b2sdk.v2`. Functions:
  `b2_upload_file(local_file: str, file_name: str) -> str` returning the public
  download URL. Authorizes account, gets bucket, uploads. Sync SDK calls run in
  a threadpool via `asyncio.to_thread`.
- **`app/routers/upload.py`**: `POST /upload` accepts `UploadFile`. Streams the
  upload to a `NamedTemporaryFile` in chunks (memory-safe via `aiofiles`),
  uploads to B2, returns `{"detail": ..., "file_url": <url>}`.
- Requires authentication (`get_current_user`).
- Error handling: catch B2 SDK errors → `HTTPException(500)` with logging.

### 4. Image generation → DeepAI (tied to a post)

- **DB change:** add nullable `image_url` String column to `post_table`.
- **Schema:** `UserPost` / `UserPostWithLikes` gain `image_url: str | None = None`.
- **`app/tasks.py`:** add `generate_image(post_id, prompt)` that POSTs to
  DeepAI text2img, parses `output_url`, then updates the post row's `image_url`
  and emails the post owner the result. Raises `APIResponseError` on failure.
- **Endpoint:** `POST /post/{post_id}/image` — requires auth, verifies the post
  exists and is owned by the current user, returns `202 Accepted`, schedules
  `generate_image` as a BackgroundTask.
- `DEEPAI_API_KEY` optional; tests mock the httpx call so CI passes with no key.

### 5. Sentry error monitoring

- In `app/main.py`, if `config.SENTRY_DSN` is set, call `sentry_sdk.init(...)`
  before app creation. No-op when DSN absent (local/test).

### 6. Deployment & CI artifacts

- **`.gitignore`:** `.venv/`, `.env`, `*.db`, `app.log*`, `__pycache__/`,
  `.pytest_cache/`, `*.pyc`.
- **`requirements.txt`:** fix typo; add `b2sdk`, `aiofiles`, `sentry-sdk`,
  `asyncpg` (Postgres driver for prod). Pin versions to those resolved in the
  current `.venv`.
- **`Dockerfile`:** slim Python base, install deps, run
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **`.github/workflows/ci.yml`:** checkout, set up Python, install
  `requirements.txt` + dev deps, run `pytest`. Triggers on push + PR.
- **Deployment guide** (in README): git init + push to GitHub, create Render
  web service, add free Render PostgreSQL, set env vars, configure
  `PROD_DATABASE_URL`. Note that `databases` needs the URL as
  `postgresql+asyncpg://...` and SQLAlchemy engine as `postgresql://...`;
  handle the scheme split in `database.py`.

## Testing Strategy

- **TDD** for each feature: write/extend tests first, then implement.
- New tests:
  - `test_user.py`: assert registration schedules/sends email (spy on task or
    assert mock called).
  - `test_upload.py`: mock `b2_upload_file`, assert `/upload` returns file_url.
  - `test_post.py` (or new): mock `generate_image`/DeepAI httpx, assert
    `POST /post/{id}/image` returns 202 and only owner can trigger.
  - `test_tasks.py`: extend for `generate_image` success + failure.
- All external HTTP (Mailgun, DeepAI, B2) mocked. No network in CI.
- Keep existing `force_rollback` test DB isolation.

## Out of Scope (YAGNI)

- Real-time generation status polling endpoint (email delivery is enough).
- Image resizing/thumbnails.
- Rate limiting.
- Switching from `databases` to SQLAlchemy async ORM.

## Risks / Notes

- DeepAI is the only non-free service; kept optional + mocked.
- Render free Postgres expires after 30 days — note in guide.
- B2 public bucket required for direct download URLs; document bucket setup.
