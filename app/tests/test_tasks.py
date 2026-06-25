import httpx
import pytest
from app.tasks import send_simple_email, APIResponseError, generate_image_and_email

@pytest.mark.anyio
async def test_send_simple_email_success(mock_httpx_client):
    await send_simple_email("test@example.com", "Test Subject", "Test Body")
    mock_httpx_client.post.assert_called()

@pytest.mark.anyio
async def test_send_simple_email_failure(mock_httpx_client):
    mock_httpx_client.post.return_value=httpx.Response(status_code=400, content="", request=httpx.Request("POST", "//"))

    with pytest.raises(APIResponseError):
        await send_simple_email("test@example.com", "Test Subject", "Test Body")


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