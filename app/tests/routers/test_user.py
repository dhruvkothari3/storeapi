import pytest
from httpx import AsyncClient
from fastapi import Request

async def register_user(async_client: AsyncClient, email: str, password: str) :

    user_details = {
        "email": email,
        "password": password
    }
    return await async_client.post("/register", json=user_details)

@pytest.mark.anyio
async def test_register_user(async_client: AsyncClient):
    response = await register_user(async_client, "test@example.com", "password123")
    assert response.status_code == 201
    assert "confirmation_url" in response.json()


@pytest.mark.anyio
async def test_register_user_sends_email(async_client: AsyncClient, mocker):
    spy = mocker.patch("app.routers.user.send_user_registeration_email")
    await register_user(async_client, "newuser@example.com", "password123")
    spy.assert_called_once()

@pytest.mark.anyio
async def test_confirm_user(async_client: AsyncClient, mocker):
    spy=mocker.spy(Request,"url_for")
    await register_user(async_client, "test@example.com", "password123")
    confirmation_url=str(spy.spy_return)
    response=await async_client.get(confirmation_url)
    assert response.status_code == 200
    

@pytest.mark.anyio
async def test_register_user_already_exists(async_client: AsyncClient, registered_user: dict):
    response = await register_user(async_client, registered_user["email"], registered_user["password"])
    assert response.status_code == 400
    assert 'Email already registered' in response.json()["detail"]

@pytest.mark.anyio
async def test_login_user_not_exist(async_client: AsyncClient, registered_user: dict):
    response = await async_client.post("/token", json={
        "email": "test@example.net",
        "password": "password123"}
    )
    assert response.status_code == 401
    
@pytest.mark.anyio
async def test_login_user_not_confirmed(async_client: AsyncClient, registered_user: dict):
    response = await async_client.post("/token", json={
        "email": registered_user["email"],
        "password": registered_user["password"]}
    )
    assert response.status_code == 401

@pytest.mark.anyio
async def test_login_user(async_client: AsyncClient, confirmed_user: dict):
    response = await async_client.post("/token", json={
        "email": confirmed_user["email"],
        "password": confirmed_user["password"]}
    )
    assert response.status_code == 200
    
    