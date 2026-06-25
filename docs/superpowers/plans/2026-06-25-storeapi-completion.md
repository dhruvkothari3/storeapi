# storeapi Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the storeapi FastAPI project — fix the broken environment and bugs, send confirmation emails on registration, add Backblaze B2 file uploads and DeepAI image generation, add Sentry, and ship deployment + CI artifacts so the repo can be published and deployed free.

**Architecture:** FastAPI + `databases`/SQLAlchemy Core async DB. External HTTP (Mailgun, DeepAI, B2) is always mocked in tests. Secrets come from env vars via pydantic-settings. Slow work (email, image gen) runs in FastAPI `BackgroundTasks`.

**Tech Stack:** Python 3.10.11, FastAPI, databases[aiosqlite]/asyncpg, SQLAlchemy Core, passlib[bcrypt==4.0.1], python-jose, httpx, b2sdk, aiofiles, sentry-sdk, pytest/pytest-mock.

**Environment note:** Run all Python via the venv interpreter: `.\.venv\Scripts\python.exe`. The shell is PowerShell; chain with `;` and `if ($?) {{ }}`.

---

## Task 1: Repair environment, dependencies, and init git

**Files:**
- Modify: `.python-version`
- Modify: `requirements.txt`
- Modify: `requirements-dev.txt`
- Delete: `.venv_broken_311/` (leftover broken venv)

- [ ] **Step 1: Confirm venv works**

Run: `.\.venv\Scripts\python.exe --version`
Expected: `Python 3.10.11`

(The venv was already rebuilt with 3.10.11. If it is missing, recreate it:
`& "$env:USERPROFILE\.pyenv\pyenv-win\versions\3.10.11\python.exe" -m venv .venv`)

- [ ] **Step 2: Fix `.python-version`**

Replace contents with:
```
3.10.11
```

- [ ] **Step 3: Rewrite `requirements.txt` with pinned, corrected deps**

```
fastapi==0.138.1
uvicorn[standard]==0.49.0
sqlalchemy==2.0.51
databases[aiosqlite]==0.9.0
asyncpg==0.30.0
python-dotenv==1.2.2
pydantic-settings==2.14.2
rich==15.0.0
asgi-correlation-id==5.0.1
python-json-logger==4.1.0
logtail-python==0.3.4
python-jose[cryptography]==3.5.0
python-multipart==0.0.32
passlib==1.7.4
bcrypt==4.0.1
httpx==0.28.1
b2sdk==2.8.1
aiofiles==24.1.0
sentry-sdk[fastapi]==2.20.0
```

Notes: fixes `sqlaLchemy` typo; pins `bcrypt==4.0.1` (passlib 1.7.4 is incompatible with bcrypt ≥4.1 — this is the "password cannot be longer than 72 bytes" bug); adds missing `httpx`; adds `asyncpg` (prod Postgres), `b2sdk`, `aiofiles`, `sentry-sdk`.

- [ ] **Step 4: Add test dep to `requirements-dev.txt`**

```
ruff
black
isort
pytest
pytest-mock
trio
```
(`trio` is harmless; `anyio` backend uses asyncio per the `anyio_backend` fixture. Keep the file otherwise unchanged.)

- [ ] **Step 5: Install everything**

Run: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt -q`
Expected: completes without error.

- [ ] **Step 6: Remove the broken venv**

Run: `Remove-Item -Recurse -Force .venv_broken_311 -ErrorAction SilentlyContinue`

- [ ] **Step 7: Initialize git (repo does not exist yet)**

Run:
```
git init
git add -A
git commit -m "chore: repair environment and pin dependencies"
```
Expected: initial commit created. (`.gitignore` already excludes `.env`, `.venv`, `*.db`.)

---

## Task 2: Config foundation — add secrets, remove hardcoded SECRET_KEY

**Files:**
- Modify: `app/config.py`
- Modify: `app/security.py:13-15`
- Modify: `.env.example`
- Modify: `.env` (local only, not committed)

- [ ] **Step 1: Rewrite `app/config.py`**

```python
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseConfig(BaseSettings):
    ENV_state: Optional[str] = "dev"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class GlobalConfig(BaseConfig):
    DATABASE_URL: Optional[str] = None
    DB_FORCE_ROLLBACK: bool = False

    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"

    MAILGUN_API_KEY: Optional[str] = None
    MAILGUN_DOMAIN: Optional[str] = None

    B2_KEY_ID: Optional[str] = None
    B2_APPLICATION_KEY: Optional[str] = None
    B2_BUCKET_NAME: Optional[str] = None

    DEEPAI_API_KEY: Optional[str] = None
    SENTRY_DSN: Optional[str] = None


class DevConfig(GlobalConfig):
    model_config = SettingsConfigDict(env_prefix="DEV_", env_file=".env", extra="ignore")


class ProdConfig(GlobalConfig):
    model_config = SettingsConfigDict(env_prefix="PROD_", env_file=".env", extra="ignore")


class TestConfig(GlobalConfig):
    model_config = SettingsConfigDict(env_prefix="TEST_", env_file=".env", extra="ignore")
    DATABASE_URL: str = "sqlite:///./test.db"
    DB_FORCE_ROLLBACK: bool = True


@lru_cache()
def get_config(env_state: str):
    configs = {"dev": DevConfig, "prod": ProdConfig, "test": TestConfig}
    return configs[env_state]()


config = get_config(BaseConfig().ENV_state)
```

This removes the debug `print()` lines and makes every subclass keep `env_file`/`extra` (the old code dropped them when overriding `model_config`).

- [ ] **Step 2: Make `app/security.py` read SECRET_KEY/ALGORITHM from config**

Replace lines 10-18 (the imports + hardcoded constants block) so it reads:
```python
from app.config import config
from app.database import database, user_table

logger = logging.getLogger(__name__)
SECRET_KEY = config.SECRET_KEY
ALGORITHM = config.ALGORITHM
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
```
Keep `SECRET_KEY` and `ALGORITHM` as module-level names — `app/tests/test_security.py` references `security.SECRET_KEY` and `security.ALGORITHM` directly.

- [ ] **Step 3: Update `.env.example` (committed template, blank values)**

```
ENV_state=dev

DEV_DATABASE_URL=sqlite:///./store.db
DEV_DB_FORCE_ROLLBACK=false

TEST_DATABASE_URL=sqlite:///./test.db
TEST_DB_FORCE_ROLLBACK=true

PROD_DATABASE_URL=

# Shared secrets (set per-env with the matching prefix, e.g. DEV_SECRET_KEY)
DEV_SECRET_KEY=
DEV_MAILGUN_API_KEY=
DEV_MAILGUN_DOMAIN=
DEV_B2_KEY_ID=
DEV_B2_APPLICATION_KEY=
DEV_B2_BUCKET_NAME=
DEV_DEEPAI_API_KEY=
DEV_SENTRY_DSN=
```

- [ ] **Step 4: Update local `.env` (NOT committed) with the same keys**

Add `DEV_MAILGUN_API_KEY=`, `DEV_MAILGUN_DOMAIN=`, etc. (blank is fine for tests; tests mock the network). TEST_ prefix needs none of these because the test config defaults to None and the HTTP is mocked.

- [ ] **Step 5: Run the security + tasks tests**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/test_security.py app/tests/test_tasks.py -q`
Expected: PASS (the email tests no longer `AttributeError` because `config.MAILGUN_*` now exists).

- [ ] **Step 6: Run full suite to confirm green baseline**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: all PASS (previously 5 failed / 16 errored — all from bcrypt + missing config, now fixed).

- [ ] **Step 7: Commit**

```
git add app/config.py app/security.py .env.example
git commit -m "fix: load secrets from config, remove hardcoded SECRET_KEY and debug prints"
```

---

## Task 3: Send confirmation email on registration (BackgroundTasks) — the primary bug

**Files:**
- Modify: `app/routers/user.py`
- Test: `app/tests/routers/test_user.py`

- [ ] **Step 1: Write the failing test**

Add to `app/tests/routers/test_user.py`:
```python
@pytest.mark.anyio
async def test_register_user_sends_email(async_client: AsyncClient, mocker):
    spy = mocker.patch("app.routers.user.send_user_registeration_email")
    await register_user(async_client, "newuser@example.com", "password123")
    spy.assert_called_once()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/routers/test_user.py::test_register_user_sends_email -q`
Expected: FAIL — `send_user_registeration_email` is never called (AssertionError: Expected 'send_user_registeration_email' to have been called once. Called 0 times).

- [ ] **Step 3: Wire the background task into `register`**

Rewrite `app/routers/user.py` register section:
```python
import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from app.database import database, user_table
from app.models.user import UserIn
from app.security import (
    authenticate_user,
    create_access_token,
    create_confirmation_token,
    get_password_hash,
    get_subject_for_type_token,
    get_user,
)
from app.tasks import send_user_registeration_email

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/register", status_code=201)
async def register(user: UserIn, background_tasks: BackgroundTasks, request: Request):
    if await get_user(user.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )
    hashed_password = get_password_hash(user.password)
    query = user_table.insert().values(email=user.email, password=hashed_password)
    logger.debug(query)
    await database.execute(query)

    confirmation_url = request.url_for(
        "confirm_email", token=create_confirmation_token(user.email)
    )
    background_tasks.add_task(
        send_user_registeration_email,
        user.email,
        confirmation_url=str(confirmation_url),
    )
    return {
        "detail": "User registered. please check your email to confirm your account",
        "confirmation_url": str(confirmation_url),
    }
```
Keep the existing `/token` and `/confirm/{token}` handlers unchanged below.

- [ ] **Step 4: Run the new test and the existing user tests**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/routers/test_user.py -q`
Expected: PASS (including existing `test_register_user`, `test_confirm_user`).

- [ ] **Step 5: Commit**

```
git add app/routers/user.py app/tests/routers/test_user.py
git commit -m "fix: send confirmation email on registration via background task"
```

---

## Task 4: File uploads to Backblaze B2

**Files:**
- Create: `app/libs/__init__.py`
- Create: `app/libs/b2.py`
- Create: `app/routers/upload.py`
- Modify: `app/main.py` (register router)
- Create: `app/tests/routers/test_upload.py`

- [ ] **Step 1: Create the B2 wrapper `app/libs/b2.py`**

```python
import logging

import b2sdk.v2 as b2

from app.config import config

logger = logging.getLogger(__name__)


def b2_api():
    info = b2.InMemoryAccountInfo()
    api = b2.B2Api(info)
    api.authorize_account("production", config.B2_KEY_ID, config.B2_APPLICATION_KEY)
    return api


def b2_upload_file(local_file: str, file_name: str) -> str:
    """Upload a local file to B2 and return its public download URL."""
    logger.info(f"Uploading {file_name} to B2")
    api = b2_api()
    uploaded = api.get_bucket_by_name(config.B2_BUCKET_NAME).upload_local_file(
        local_file=local_file,
        file_name=file_name,
    )
    download_url = api.get_download_url_for_fileid(uploaded.id_)
    logger.info(f"Uploaded {file_name} to B2, url={download_url}")
    return download_url
```

- [ ] **Step 2: Create `app/libs/__init__.py`**

```python
```
(empty file)

- [ ] **Step 3: Write the failing upload test `app/tests/routers/test_upload.py`**

```python
import contextlib
import os
import pathlib
import tempfile

import pytest
from httpx import AsyncClient


@pytest.fixture()
def sample_image(fs_tmp_path: pathlib.Path = None) -> bytes:
    return b"fake-image-bytes"


@pytest.fixture(autouse=True)
def mock_b2_upload(mocker):
    return mocker.patch(
        "app.routers.upload.b2_upload_file",
        return_value="https://fake-b2.com/files/test.png",
    )


@pytest.mark.anyio
async def test_upload_requires_auth(async_client: AsyncClient):
    response = await async_client.post(
        "/upload", files={"file": ("test.png", b"data", "image/png")}
    )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_upload_file(async_client: AsyncClient, logged_in_token: str):
    response = await async_client.post(
        "/upload",
        files={"file": ("test.png", b"fake-image-bytes", "image/png")},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    assert response.status_code == 201
    assert response.json()["file_url"] == "https://fake-b2.com/files/test.png"
```

- [ ] **Step 4: Run it to verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/routers/test_upload.py -q`
Expected: FAIL — `/upload` route does not exist (404, and import error for `app.routers.upload`).

- [ ] **Step 5: Implement `app/routers/upload.py`**

```python
import logging
import tempfile
from typing import Annotated

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.libs.b2 import b2_upload_file
from app.models.user import User
from app.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

CHUNK_SIZE = 1024 * 1024  # 1 MB


@router.post("/upload", status_code=201)
async def upload_file(
    file: UploadFile,
    current_user: Annotated[User, Depends(get_current_user)],
):
    try:
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp_path = tmp.name
            async with aiofiles.open(tmp_path, "wb") as out:
                while chunk := await file.read(CHUNK_SIZE):
                    await out.write(chunk)
            file_url = b2_upload_file(local_file=tmp_path, file_name=file.filename)
    except Exception as exc:  # noqa: BLE001
        logger.error("Upload failed", extra={"error": str(exc)})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error uploading the file",
        ) from exc

    return {"detail": f"Successfully uploaded {file.filename}", "file_url": file_url}
```

- [ ] **Step 6: Register the router in `app/main.py`**

After `from app.routers.user import router as user_router` add:
```python
from app.routers.upload import router as upload_router
```
After `app.include_router(user_router)` add:
```python
app.include_router(upload_router)
```

- [ ] **Step 7: Run the upload tests**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/routers/test_upload.py -q`
Expected: PASS (both auth-required and successful upload).

- [ ] **Step 8: Run full suite**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: all PASS.

- [ ] **Step 9: Commit**

```
git add app/libs app/routers/upload.py app/main.py app/tests/routers/test_upload.py
git commit -m "feat: add Backblaze B2 file upload endpoint"
```

---

## Task 5: Image generation tied to a post (DeepAI, mocked in tests)

**Files:**
- Modify: `app/database.py` (add `image_url` column)
- Modify: `app/models/post.py` (add `image_url` to schemas)
- Modify: `app/tasks.py` (add `generate_image_and_email`)
- Modify: `app/routers/post.py` (add `POST /post/{post_id}/image`)
- Test: `app/tests/test_tasks.py`, `app/tests/routers/test_post.py`

- [ ] **Step 1: Add `image_url` column to `post_table` in `app/database.py`**

Change the `post` table definition to:
```python
post_table = sqlalchemy.Table(
    "post",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True),
    sqlalchemy.Column("body", sqlalchemy.String),
    sqlalchemy.Column(
        "user_id", sqlalchemy.Integer, sqlalchemy.ForeignKey("user.id"), nullable=False
    ),
    sqlalchemy.Column("image_url", sqlalchemy.String, nullable=True),
)
```

- [ ] **Step 2: Add `image_url` to post schemas in `app/models/post.py`**

Change `UserPost`:
```python
class UserPost(UserPostIn):
    id: int
    user_id: int
    image_url: str | None = None
    model_config = ConfigDict(from_attributes=True)
```
(`UserPostWithLikes` inherits it; no other change needed.)

- [ ] **Step 3: Write the failing task test**

Add to `app/tests/test_tasks.py`:
```python
from app.tasks import generate_image_and_email


@pytest.mark.anyio
async def test_generate_image_calls_deepai(mock_httpx_client, mocker):
    mock_httpx_client.post.return_value = httpx.Response(
        status_code=200,
        json={"output_url": "https://deepai.com/img.png"},
        request=httpx.Request("POST", "//"),
    )
    update_spy = mocker.patch("app.tasks.database.execute", new=mocker.AsyncMock())
    email_spy = mocker.patch("app.tasks.send_simple_email", new=mocker.AsyncMock())

    await generate_image_and_email(post_id=1, prompt="a cat", to="user@example.com")

    mock_httpx_client.post.assert_called()
    update_spy.assert_awaited()
    email_spy.assert_awaited()
```

- [ ] **Step 4: Run it to verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/test_tasks.py::test_generate_image_calls_deepai -q`
Expected: FAIL — `cannot import name 'generate_image_and_email'`.

- [ ] **Step 5: Implement the task in `app/tasks.py`**

Add imports at top (`database`, `post_table`) and the new functions:
```python
from app.database import database, post_table


async def call_deepai_image_api(prompt: str) -> str:
    logger.info("Calling DeepAI image API")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                "https://api.deepai.org/api/text2img",
                data={"text": prompt},
                headers={"api-key": config.DEEPAI_API_KEY or ""},
                timeout=60,
            )
            response.raise_for_status()
            return response.json()["output_url"]
        except httpx.HTTPStatusError as exc:
            raise APIResponseError(
                f"DeepAI request failed: {exc.response.status_code}"
            ) from exc


async def generate_image_and_email(post_id: int, prompt: str, to: str):
    image_url = await call_deepai_image_api(prompt)
    query = (
        post_table.update()
        .where(post_table.c.id == post_id)
        .values(image_url=image_url)
    )
    await database.execute(query)
    await send_simple_email(
        to,
        "Your generated image is ready",
        f"Your image for prompt '{prompt}' is ready: {image_url}",
    )
    return image_url
```

- [ ] **Step 6: Run the task test**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/test_tasks.py::test_generate_image_calls_deepai -q`
Expected: PASS.

- [ ] **Step 7: Write the failing endpoint tests**

Add to `app/tests/routers/test_post.py`:
```python
@pytest.mark.anyio
async def test_generate_image_for_post(
    async_client: AsyncClient, created_post: dict, logged_in_token: str, mocker
):
    task_spy = mocker.patch(
        "app.routers.post.generate_image_and_email", new=mocker.AsyncMock()
    )
    response = await async_client.post(
        f"/post/{created_post['id']}/image",
        json={"prompt": "a cat astronaut"},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    assert response.status_code == 202


@pytest.mark.anyio
async def test_generate_image_post_not_found(
    async_client: AsyncClient, logged_in_token: str
):
    response = await async_client.post(
        "/post/9999/image",
        json={"prompt": "x"},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    assert response.status_code == 404
```

- [ ] **Step 8: Run them to verify they fail**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/routers/test_post.py -k generate_image -q`
Expected: FAIL — route does not exist (404 for the first test too because route missing → actually 405/404; it will not be 202).

- [ ] **Step 9: Implement the endpoint in `app/routers/post.py`**

Add a request model and import. Near the other model imports add:
```python
from pydantic import BaseModel
from fastapi import BackgroundTasks, status
from app.tasks import generate_image_and_email
```
Add the schema (top of file, after imports):
```python
class ImagePromptIn(BaseModel):
    prompt: str
```
Add the route at the end of the file:
```python
@router.post("/post/{post_id}/image", status_code=status.HTTP_202_ACCEPTED)
async def generate_post_image(
    post_id: int,
    prompt: ImagePromptIn,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
):
    post = await find_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=403, detail="You can only generate images for your own posts"
        )
    background_tasks.add_task(
        generate_image_and_email,
        post_id=post_id,
        prompt=prompt.prompt,
        to=current_user.email,
    )
    return {"detail": "Image generation started. You will be emailed when it is ready."}
```
Note: `current_user.email` — `get_current_user` returns the DB row which has `email`. The `User` model also has `email`. OK.

- [ ] **Step 10: Run the endpoint tests**

Run: `.\.venv\Scripts\python.exe -m pytest app/tests/routers/test_post.py -k generate_image -q`
Expected: PASS.

- [ ] **Step 11: Run full suite**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: all PASS.

- [ ] **Step 12: Commit**

```
git add app/database.py app/models/post.py app/tasks.py app/routers/post.py app/tests
git commit -m "feat: add DeepAI image generation tied to a post via background task"
```

---

## Task 6: Sentry error monitoring

**Files:**
- Modify: `app/main.py`

- [ ] **Step 1: Initialize Sentry conditionally in `app/main.py`**

After `configured_logging()` and the imports, before `app = FastAPI(...)`, add:
```python
import sentry_sdk

from app.config import config

if config.SENTRY_DSN:
    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        traces_sample_rate=1.0,
        send_default_pii=False,
    )
```
(Place the `import sentry_sdk` with the other top imports; the `if` block can sit just above `app = FastAPI(lifespan=lifespan)`.)

- [ ] **Step 2: Add a debug route to verify Sentry (optional, kept for the course)**

Add near the bottom of `app/main.py`:
```python
@app.get("/sentry-debug")
async def trigger_error():
    return 1 / 0
```

- [ ] **Step 3: Verify the app imports cleanly with no DSN set**

Run: `.\.venv\Scripts\python.exe -c "import app.main"`
Expected: no error (Sentry init skipped because `SENTRY_DSN` is None in dev/test).

- [ ] **Step 4: Run full suite**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: all PASS.

- [ ] **Step 5: Commit**

```
git add app/main.py
git commit -m "feat: add optional Sentry error monitoring"
```

---

## Task 7: Production database handling (SQLite vs Postgres)

**Files:**
- Modify: `app/database.py`

- [ ] **Step 1: Make `connect_args` conditional on SQLite**

Replace the engine/database block in `app/database.py`:
```python
import databases
import sqlalchemy

from app.config import config

metadata = sqlalchemy.MetaData()

DATABASE_URL = config.DATABASE_URL or "sqlite:///./store.db"
is_sqlite = DATABASE_URL.startswith("sqlite")

connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = sqlalchemy.create_engine(DATABASE_URL, connect_args=connect_args)

database = databases.Database(
    DATABASE_URL,
    force_rollback=config.DB_FORCE_ROLLBACK,
)
```
Leave the table definitions and `metadata.create_all(engine)` at the bottom unchanged.

Note: the `databases` library accepts `postgresql://...` and uses asyncpg automatically when installed. SQLAlchemy's sync `create_engine` (used only for `create_all`) also accepts `postgresql://...`. No scheme rewriting needed as long as `asyncpg` and a sync driver are present — `create_all` on Postgres uses psycopg/pg8000; to avoid adding a sync driver, guard `create_all` for SQLite only.

- [ ] **Step 2: Guard `create_all` so prod doesn't need a sync Postgres driver**

Change the final line `metadata.create_all(engine)` to:
```python
if is_sqlite:
    metadata.create_all(engine)
```
For Postgres, tables are created at startup via the lifespan (add below).

- [ ] **Step 3: Create tables on startup in `app/main.py` lifespan**

In the `lifespan` function in `app/main.py`, after `await database.connect()` add:
```python
    from app.database import engine, metadata
    metadata.create_all(engine)
```
Wrap in try/except is unnecessary; `create_all` is idempotent. For Postgres this requires a sync driver. Simpler portfolio approach: keep SQLite for the demo deploy. **Decision:** default the Render deploy to SQLite on a persistent disk OR document Postgres with `psycopg2-binary`. See Task 8 guide. For now, leave `create_all` SQLite-guarded and document the Postgres path in the README.

- [ ] **Step 4: Run full suite**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: all PASS.

- [ ] **Step 5: Commit**

```
git add app/database.py app/main.py
git commit -m "feat: support non-SQLite databases for production"
```

---

## Task 8: Deployment artifacts, CI, and README guide

**Files:**
- Modify: `.gitignore`
- Create: `Dockerfile`
- Create: `.dockerignore`
- Create: `.github/workflows/ci.yml`
- Create: `README.md`

- [ ] **Step 1: Expand `.gitignore`**

```
.DS_store
*.pyc
__pycache__/
.env
*.db
.venv
.venv_broken_311/
.vscode/
*.png
*.log
app.log*
.pytest_cache/
.ruff_cache/
```

- [ ] **Step 2: Create `Dockerfile`**

```dockerfile
FROM python:3.10-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV ENV_state=prod
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

- [ ] **Step 3: Create `.dockerignore`**

```
.venv
.venv_broken_311
__pycache__
*.pyc
.git
.pytest_cache
.ruff_cache
*.db
*.log
.env
docs
```

- [ ] **Step 4: Create `.github/workflows/ci.yml`**

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    env:
      ENV_state: test
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.10"
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt -r requirements-dev.txt
      - name: Run tests
        run: pytest -q
```

- [ ] **Step 5: Create `README.md` with run + deploy guide**

```markdown
# storeapi

A REST API built with FastAPI: users (JWT auth + email confirmation), posts,
comments, likes, Backblaze B2 file uploads, and DeepAI background image
generation. Structured logging with correlation IDs, optional Sentry.

## Local development

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env            # fill in secrets (optional for local)
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs

## Running tests

```bash
pytest -q
```
All external services (Mailgun, DeepAI, Backblaze) are mocked in tests — no
network or API keys required.

## Environment variables

Set with the prefix matching `ENV_state` (`DEV_`, `PROD_`, `TEST_`):

| Variable | Purpose |
|----------|---------|
| `<P>_DATABASE_URL` | DB connection string |
| `<P>_SECRET_KEY` | JWT signing key |
| `<P>_MAILGUN_API_KEY` / `<P>_MAILGUN_DOMAIN` | Email (Mailgun) |
| `<P>_B2_KEY_ID` / `<P>_B2_APPLICATION_KEY` / `<P>_B2_BUCKET_NAME` | File uploads |
| `<P>_DEEPAI_API_KEY` | Image generation (optional) |
| `<P>_SENTRY_DSN` | Error monitoring (optional) |

## Deploy to Render (free)

1. Push to GitHub (see below).
2. On https://render.com, **New > Web Service**, connect the repo.
3. Environment: **Docker** (uses the included `Dockerfile`).
4. Add environment variables: set `ENV_state=prod` and every `PROD_*` secret.
5. **Database:** either
   - Quick demo: set `PROD_DATABASE_URL=sqlite:///./store.db` and add a Render
     persistent disk mounted at `/app`, or
   - Postgres: **New > PostgreSQL** (free), copy its **Internal Database URL**,
     set `PROD_DATABASE_URL` to it, and add `psycopg2-binary` to
     `requirements.txt` (needed for table creation). Render free Postgres
     expires after 30 days.
6. Deploy. Render builds the Docker image and runs uvicorn on `$PORT`.

## Push to GitHub

```bash
git init               # if not already a repo
git add -A
git commit -m "Initial commit"
gh repo create storeapi --public --source=. --push
# or: git remote add origin https://github.com/<you>/storeapi.git && git push -u origin main
```
```

- [ ] **Step 6: Verify CI workflow is valid YAML**

Run: `.\.venv\Scripts\python.exe -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml'))"`
Expected: no error. (If PyYAML missing: `.\.venv\Scripts\python.exe -m pip install pyyaml -q` first.)

- [ ] **Step 7: Final full suite run**

Run: `.\.venv\Scripts\python.exe -m pytest -q`
Expected: all PASS.

- [ ] **Step 8: Commit**

```
git add .gitignore Dockerfile .dockerignore .github README.md
git commit -m "chore: add Docker, CI, gitignore, and deployment README"
```

---

## Task 9: Push to GitHub and deploy (manual, user-driven)

**This task requires the user's GitHub/Render accounts and is done interactively.**

- [ ] **Step 1: Create the GitHub repo and push**

Run (requires `gh auth login` done):
```
gh repo create storeapi --public --source=. --push
```
Or set a remote manually and `git push -u origin main`.

- [ ] **Step 2: Confirm CI passes on GitHub**

Check the Actions tab — the `CI` workflow should run `pytest` and pass.

- [ ] **Step 3: Create the Render web service**

Follow README "Deploy to Render" steps. Set `ENV_state=prod` and `PROD_*` env vars in the Render dashboard.

- [ ] **Step 4: Verify the live deployment**

Visit `https://<your-app>.onrender.com/docs` and confirm the Swagger UI loads
and `/post` returns `200`.

---

## Self-Review Notes

- **Spec coverage:** Foundation/bugs → Tasks 1-2; confirmation email → Task 3;
  B2 uploads → Task 4; DeepAI image gen tied to post → Task 5; Sentry → Task 6;
  prod DB → Task 7; .gitignore/Dockerfile/CI/requirements/deploy guide → Task 8;
  GitHub push + Render deploy → Task 9. All spec sections covered.
- **Secrets:** env vars + `.env.example` committed (Task 2). Hardcoded SECRET_KEY
  removed; `security.SECRET_KEY`/`ALGORITHM` preserved as module names for tests.
- **bcrypt bug** (password >72 bytes) fixed by pinning `bcrypt==4.0.1` (Task 1).
- **httpx missing from requirements** fixed (Task 1).
- **Type consistency:** task name `generate_image_and_email(post_id, prompt, to)`
  used identically in tasks.py, its test, and the router. `b2_upload_file(local_file,
  file_name) -> str` consistent across lib, router, and test mock.
```
