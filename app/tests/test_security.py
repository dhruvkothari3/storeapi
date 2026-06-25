import pytest
from jose import jwt
from app import security

def test_access_token_expired():
    assert security.access_token_expired() ==30

def test_create_access_token():
    token=security.create_access_token("test@gmail.com")
    assert {"sub":"test@gmail.com", "type": "access"}.items()<=jwt.decode(token,security.SECRET_KEY,algorithms=[security.ALGORITHM]).items()

def test_create_confirmation_token():
    token=security.create_confirmation_token("test@gmail.com")
    assert {"sub":"test@gmail.com", "type": "confirmation"}.items()<=jwt.decode(token,security.SECRET_KEY,algorithms=[security.ALGORITHM]).items()



def test_get_subject_for_token_type_valid_confirmation():
    email="test@gmail.com"
    token=security.create_confirmation_token("test@gmail.com")
    assert email==security.get_subject_for_type_token(token,"confirmation")
    
def test_get_subject_for_token_type_valid_access():
    email="test@gmail.com"
    token=security.create_access_token(email)
    assert email==security.get_subject_for_type_token(token,"access")

def test_get_subject_for_token_type_expired(mocker):
    mocker.patch("app.security.access_token_expired", return_value=-1)
    email="test@example.com"
    token=security.create_access_token(email)
    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_type_token(token,"access")
        assert exc_info.value.detail=="token has expired"

def test_get_subject_for_token_type_invalid_token():
    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_type_token("invalidtoken","access")
        assert exc_info.value.detail=="invalid token"

def test_get_subject_for_token_type_missing_sub():
    payload={"type":"access"}
    token=jwt.encode(payload,security.SECRET_KEY,algorithm=security.ALGORITHM)
    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_type_token(token,"access")
        assert exc_info.value.detail=="token is missing sub field"

def test_get_subject_for_token_type_invalid_type():
    email="test@example.com"
    token=security.create_access_token(email)
    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_type_token(token,"confirmation")
        assert exc_info.value.detail=="invalid token type"
    

def test_get_password_hash():
    password="mysecretpassword"
    assert security.verify_password(password,security.get_password_hash(password))

@pytest.mark.anyio
async def test_get_user(registered_user: dict):
    user=await security.get_user(registered_user["email"])
    assert user.email==registered_user["email"]

@pytest.mark.anyio
async def test_authenticate_user(confirmed_user: dict):
    
    user=await security.authenticate_user(confirmed_user["email"],confirmed_user["password"])
    assert user.email==confirmed_user["email"]


@pytest.mark.anyio
async def test_get_current_user(registered_user: dict):
    token=security.create_access_token(registered_user["email"])
    user=await security.get_current_user(token)
    assert user.email==registered_user["email"]

def test_confirmation_token_expired():
    assert security.confirm_token_expired() ==1440


@pytest.mark.anyio
async def get_current_user_wrong_type_token(registered_user: dict):
    token=security.create_confirmation_token(registered_user["email"])
    with pytest.raises(security.credentials_exception.__class__):
        await security.get_current_user(token)