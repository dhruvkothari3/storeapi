import pytest
from httpx import AsyncClient

from app.tests.conftest import logged_in_token


async def create_post(
    body: str, async_client: AsyncClient, logged_in_token: str
) -> dict:
    response = await async_client.post(
        "/post",
        json={"body": body},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    return response.json()


@pytest.fixture()
async def created_post(async_client: AsyncClient, logged_in_token: str):
    return await create_post("Test Post", async_client, logged_in_token=logged_in_token)


@pytest.mark.anyio
async def test_create_post(
    async_client: AsyncClient, logged_in_token: str, confirmed_user: dict
):
    name = "New Post"
    response = await async_client.post(
        "/post",
        json={"body": name},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )

    assert response.status_code == 200
    assert {
        "id": 1,
        "body": name,
        "user_id": confirmed_user["id"],
    }.items() <= response.json().items()


@pytest.mark.anyio
async def test_get_post(async_client: AsyncClient, created_post: dict):
    response = await async_client.get("/post")
    assert response.status_code == 200
    assert {**created_post, "likes": 0} in response.json()


async def create_comment(
    post_id: int, body: str, async_client: AsyncClient, logged_in_token: str
) -> dict:
    response = await async_client.post(
        "/comment",
        json={"post_id": post_id, "body": body},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    return response.json()


@pytest.fixture()
async def created_comment(
    async_client: AsyncClient, created_post: dict, logged_in_token: str
):
    return await create_comment(
        created_post["id"], "Test Comment", async_client, logged_in_token
    )


@pytest.mark.anyio
async def test_create_comment(
    async_client: AsyncClient,
    created_post: dict,
    logged_in_token: str,
    confirmed_user: dict,
):
    response = await async_client.post(
        "/comment",
        json={"post_id": created_post["id"], "body": "Test Comment"},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    assert response.status_code == 200
    assert {
        "id": 1,
        "post_id": created_post["id"],
        "body": "Test Comment",
        "user_id": confirmed_user["id"],
    }.items() <= response.json().items()


@pytest.mark.anyio
async def test_get_comment(
    async_client: AsyncClient, created_comment: dict, created_post: dict
):
    response = await async_client.get(f"/post/{created_post['id']}/comments")
    assert response.status_code == 200
    assert response.json() == [created_comment]


@pytest.mark.anyio
async def test_post_with_comments(
    async_client: AsyncClient, created_post: dict, created_comment: dict
):
    response = await async_client.get(f"/post/{created_post['id']}")
    assert response.status_code == 200
    expected_response = {
        "post": {**created_post, "likes": 0},
        "comments": [created_comment],
    }
    assert response.json() == expected_response


async def like_post(
    post_id: int, async_client: AsyncClient, logged_in_token: str
) -> dict:
    response = await async_client.post(
        "/like",
        json={"post_id": post_id},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    return response.json()


@pytest.mark.anyio
async def test_like_post(
    async_client: AsyncClient, created_post: dict, logged_in_token: str
):
    response = await async_client.post(
        "/like",
        json={"post_id": created_post["id"]},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    assert response.status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize(
    "sort,expected_order",
    [
        ("new", [2, 1]),
        ("old", [1, 2]),
    ],
)
async def test_get_all_post_sorting(
    async_client: AsyncClient,
    logged_in_token: str,
    sort: str,
    expected_order: list[int],
):
    # Create multiple posts with different like counts
    await create_post("Post 1", async_client, logged_in_token)
    await create_post("Post 2", async_client, logged_in_token)

    response = await async_client.get("/post", params={"sort": sort})
    assert response.status_code == 200
    data = response.json()
    post_ids = [post["id"] for post in data]
    assert post_ids == expected_order

@pytest.mark.anyio
async def test_generate_image_for_post(
    async_client: AsyncClient, created_post: dict, logged_in_token: str, mocker
):
    mocker.patch("app.routers.post.generate_image_and_email", new=mocker.AsyncMock())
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


@pytest.mark.anyio
async def test_get_all_post_sort_likes(async_client: AsyncClient, logged_in_token: str):
    # Create multiple posts with different like counts
    await create_post("Post 1", async_client, logged_in_token)
    await create_post("Post 2", async_client, logged_in_token)
    await like_post(1, async_client, logged_in_token)

    response = await async_client.get("/post", params={"sort": "most_liked"})
    assert response.status_code == 200
    data = response.json()
    post_ids = [post["id"] for post in data]
    assert post_ids == [1, 2]
