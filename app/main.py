import logging

from app.logging_conf import configured_logging

configured_logging()  # ✅ FIRST LINE

from contextlib import asynccontextmanager

from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import FastAPI, HTTPException
from fastapi.exception_handlers import http_exception_handler as fastapi_http_exception_handler

from app.database import database
from app.routers.post import router as post_router
from app.routers.upload import router as upload_router
from app.routers.user import router as user_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up 321...")
    await database.connect()
    yield
    await database.disconnect()


app = FastAPI(lifespan=lifespan)
app.add_middleware(CorrelationIdMiddleware)

app.include_router(post_router)
app.include_router(user_router)
app.include_router(upload_router)

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request, exc: HTTPException):
    logger.error(
        "HTTP Exception",
        extra={
            "detail": exc.detail,
            "status_code": exc.status_code,
            "path": request.url.path,
        },
    )
    return await fastapi_http_exception_handler(request, exc)

