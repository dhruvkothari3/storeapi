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

    confirmation_url = str(
        request.url_for("confirm_email", token=create_confirmation_token(user.email))
    )
    background_tasks.add_task(
        send_user_registeration_email,
        user.email,
        confirmation_url=confirmation_url,
    )
    return {
        "detail": "User registered. please check your email to confirm your account",
        "confirmation_url": confirmation_url,
    }
@router.post("/token")
async def login(user: UserIn):
    user = await authenticate_user(user.email, user.password)
    access_token = create_access_token(user.email)
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/confirm/{token}")
async def confirm_email(token: str):
    email = get_subject_for_type_token(token, "confirmation")
    query = user_table.update().where(user_table.c.email == email).values(confirmed=True)
    await database.execute(query)
    return {"message": "Email confirmed successfully"}