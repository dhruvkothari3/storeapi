# storeapi

A REST API built with **FastAPI**: users (JWT auth + email confirmation), posts,
comments, likes, Backblaze B2 file uploads, and DeepAI background image
generation. Structured logging with correlation IDs and email obfuscation, plus
optional Sentry error monitoring.

## Features

- **Auth** — register, JWT login, email-confirmation tokens
- **Posts / comments / likes** — with sorting (new / old / most liked)
- **File uploads** — streamed to Backblaze B2
- **Image generation** — DeepAI text-to-image, run as a background task and
  emailed to the user when ready
- **Background tasks** — confirmation emails and image generation
- **Observability** — correlation IDs, rotating file logs, optional Sentry

## Local development

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (use: source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env          # then fill in secrets (optional for local)
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive Swagger UI.

## Running tests

```bash
pytest -q
```

All external services (Mailgun, DeepAI, Backblaze) are mocked in tests — no
network access or API keys required.

## Environment variables

Variables are read with the prefix matching `ENV_state` (`DEV_`, `PROD_`,
`TEST_`). For example, in production set `PROD_SECRET_KEY`, `PROD_DATABASE_URL`,
etc.

| Variable (per-env prefix) | Purpose |
|---------------------------|---------|
| `DATABASE_URL` | DB connection string |
| `SECRET_KEY` | JWT signing key |
| `MAILGUN_API_KEY` / `MAILGUN_DOMAIN` | Email (Mailgun) |
| `B2_KEY_ID` / `B2_APPLICATION_KEY` / `B2_BUCKET_NAME` | File uploads |
| `DEEPAI_API_KEY` | Image generation (optional) |
| `SENTRY_DSN` | Error monitoring (optional) |

## Deploy to Render (free)

1. Push to GitHub (see below).
2. On https://render.com, choose **New > Web Service** and connect the repo.
3. Set the runtime to **Docker** (uses the included `Dockerfile`).
4. Add environment variables: set `ENV_state=prod` plus every `PROD_*` secret you
   need.
5. **Database** — pick one:
   - *Quick demo:* set `PROD_DATABASE_URL=sqlite:///./store.db` and attach a
     Render persistent disk mounted at `/app` so the SQLite file survives
     restarts.
   - *PostgreSQL:* create **New > PostgreSQL** (free tier), copy its **Internal
     Database URL**, set `PROD_DATABASE_URL` to it, and add `psycopg2-binary` to
     `requirements.txt` (needed for table creation at startup). Render's free
     Postgres instance expires after 30 days.
6. Deploy. Render builds the Docker image and runs uvicorn on `$PORT`.

## Push to GitHub

```bash
git init               # if not already a repo
git add -A
git commit -m "Initial commit"
gh repo create storeapi --public --source=. --push
# or: git remote add origin https://github.com/<you>/storeapi.git && git push -u origin main
```

## Continuous Integration

Every push and pull request to `main` runs the test suite via GitHub Actions
(`.github/workflows/ci.yml`).
