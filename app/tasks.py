import logging
import httpx

from app.config import config
from app.database import database, post_table

logger=logging.getLogger(__name__)

class APIResponseError(Exception):
    pass

async def send_simple_email(to:str, subject:str,body:str):
    logger.info(f"Sending email to {to} with subject '{subject}'")
    async with httpx.AsyncClient() as client:
        try:
            response=await client.post(
                f"https://api.mailgun.net/v3/{config.MAILGUN_DOMAIN}/messages",
                auth=("api", config.MAILGUN_API_KEY),
                data={
                    "from": f"Dhruv Kothari <mailgun@{config.MAILGUN_DOMAIN}>",
                    "to": [to],
                    "subject": subject,
                    "text": body
                }
            )
            response.raise_for_status()
            logger.debug(response.content)
            return response
        except httpx.HTTPStatusError as exc:
            raise APIResponseError(f"Failed to send email: {exc.response.status_code} - {exc.response.text}") from exc

async def send_user_registeration_email(email:str, confirmation_url:str):
    return await send_simple_email(
        email,
        "Successfully registered",
        (
            f"Welcome to our app! Please confirm your email by clicking the following link: {confirmation_url}"
        )
    )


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