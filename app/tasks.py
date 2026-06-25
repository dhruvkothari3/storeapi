import logging
import httpx

from app.config import config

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