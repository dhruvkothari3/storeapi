import pytest
from httpx import AsyncClient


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
