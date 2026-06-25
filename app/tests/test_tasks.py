import httpx
import pytest
from app.tasks import send_simple_email, APIResponseError

@pytest.mark.anyio
async def test_send_simple_email_success(mock_httpx_client):
    await send_simple_email("test@example.com", "Test Subject", "Test Body")
    mock_httpx_client.post.assert_called()

@pytest.mark.anyio
async def test_send_simple_email_failure(mock_httpx_client):
    mock_httpx_client.post.return_value=httpx.Response(status_code=400, content="", request=httpx.Request("POST", "//"))

    with pytest.raises(APIResponseError):
        await send_simple_email("test@example.com", "Test Subject", "Test Body")