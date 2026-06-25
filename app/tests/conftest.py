import os

# Must be set BEFORE any app import so the config singleton is built as
# TestConfig (isolated test.db, force_rollback, no Sentry/email side effects).
os.environ["ENV_state"] = "test"

from unittest.mock import Mock, AsyncMock  # noqa: E402
from httpx import Response, AsyncClient, Request  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402, F811
from typing import AsyncGenerator, Generator  # noqa: E402

from app.database import database, metadata, engine, user_table  # noqa: E402
from app.main import app  # noqa: E402

# -------------------------------
# Configure anyio backend for async tests
# -------------------------------
@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"

# -------------------------------
# Sync test client (if needed)
# -------------------------------
@pytest.fixture()
def client() -> Generator:
    yield TestClient(app)

# -------------------------------
# Async database fixture
# -------------------------------
@pytest.fixture(scope="function")
async def db() -> AsyncGenerator:
    # Drop and recreate tables for each test
    metadata.drop_all(engine)
    metadata.create_all(engine)
    await database.connect()
    yield database
    await database.disconnect()


# -------------------------------
# Async test client fixture
# -------------------------------
@pytest.fixture()
async def async_client(db: AsyncGenerator) -> AsyncGenerator:
    """
    Depends on db fixture to ensure DB is connected before client is used
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
@pytest.fixture()
async def registered_user(async_client: AsyncClient) -> dict:
    user_details={
        "email":"test@example.com",
        "password":"password123"
    }
    await async_client.post("/register", json=user_details)
    query=user_table.select().where(user_table.c.email==user_details["email"])
    user=await database.fetch_one(query)
    user_details["id"]=user.id
    return user_details

@pytest.fixture()
async def confirmed_user(registered_user:dict) ->dict:
    query=user_table.update().where(user_table.c.id==registered_user["id"]).values(confirmed=True)
    await database.execute(query)
    return registered_user

@pytest.fixture()
async def logged_in_token(async_client: AsyncClient, confirmed_user: dict) -> str:
    response=await async_client.post("/token", json={
        "email":confirmed_user["email"],
        "password":confirmed_user["password"]
    })
    return response.json()["access_token"]

@pytest.fixture(autouse=True)
def mock_httpx_client(mocker):
    mocked_client=mocker.patch("app.tasks.httpx.AsyncClient")
    mocked_async_client=Mock()
    response=Response(status_code=200,content="",request=Request("POST","//"))
    mocked_async_client.post=AsyncMock(return_value=response)
    mocked_client.return_value.__aenter__.return_value=mocked_async_client
    return mocked_async_client