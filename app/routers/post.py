import logging
from enum import Enum
from typing import Annotated

import sqlalchemy
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel

from app.database import database, post_table, like_table
from app.models.post import (
    Comment,
    CommentIn,
    PostLike,
    PostLikeIn,
    UserPost,
    UserPostIn,
    UserPostWithComments,
    UserPostWithLikes,
)
from app.models.user import User
from app.security import get_current_user
from app.tasks import generate_image_and_email

router = APIRouter()


class ImagePromptIn(BaseModel):
    prompt: str

logger = logging.getLogger(__name__)

select_post_and_likes = (
    sqlalchemy.select(post_table, sqlalchemy.func.count(like_table.c.id).label("likes"))
    .select_from(post_table.outerjoin(like_table))
    .group_by(post_table.c.id)
)
class PostSorting(str,Enum):
    new="new"
    old="old"
    most_liked="most_liked"



async def find_post(post_id: int):
    from app.database import database, post_table

    logger.info(f"Fetching post {post_id}")

    query = post_table.select().where(post_table.c.id == post_id)
    logger.debug(query)
    return await database.fetch_one(query)


@router.post("/post", response_model=UserPost)
async def create_post(
    post: UserPostIn, current_user: Annotated[User, Depends(get_current_user)]
):
    from app.database import database, post_table

    logger.info(f"Creating post {post}")

    data = {**post.model_dump(), "user_id": current_user.id}
    query = post_table.insert().values(data)
    last_record_id = await database.execute(query)
    logger.debug(f"Created post {last_record_id}")
    return {**data, "id": last_record_id}


@router.get("/post", response_model=list[UserPostWithLikes])
async def get_all_posts(sort: PostSorting = PostSorting.new):
    from app.database import database, post_table

    logger.info("Fetching all posts")

    
    query = select_post_and_likes
    if sort == PostSorting.new:
        query = query.order_by(post_table.c.id.desc())

    elif sort == PostSorting.old:
        query = query.order_by(post_table.c.id.asc())

    elif sort == PostSorting.most_liked:
        query=select_post_and_likes.order_by(sqlalchemy.desc("likes"))
    logger.debug(query)
    return await database.fetch_all(query)



@router.post("/comment", response_model=Comment)
async def create_comment(
    comment: CommentIn, current_user: Annotated[User, Depends(get_current_user)]
):
    from app.database import comment_table, database

    post = await find_post(comment.post_id)

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    data = {**comment.model_dump(), "user_id": current_user.id}
    query = comment_table.insert().values(data)
    last_record_id = await database.execute(query)
    return {**data, "id": last_record_id}


@router.get("/post/{post_id}/comments", response_model=list[Comment])
async def get_comments(post_id: int):
    from app.database import comment_table, database

    query = comment_table.select().where(comment_table.c.post_id == post_id)
    logger.debug(query)
    return await database.fetch_all(query)


@router.get("/post/{post_id}", response_model=UserPostWithComments)
async def get_post_with_comments(post_id: int):
    query = select_post_and_likes.where(post_table.c.id == post_id)
    logger.debug(query)
    post = await database.fetch_one(query)
    if not post:
        logger.warning(f"Post {post_id} not found")
        raise HTTPException(status_code=404, detail="Post not found")

    return {"post": post, "comments": await get_comments(post_id)}


@router.post("/like", response_model=PostLike)
async def like_post(
    like: PostLikeIn, current_user: Annotated[User, Depends(get_current_user)]
):
    from app.database import database, like_table

    post = await find_post(like.post_id)

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    data = {**like.model_dump(), "user_id": current_user.id}
    query = like_table.insert().values(data)
    last_record_id = await database.execute(query)
    return {**data, "id": last_record_id}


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
