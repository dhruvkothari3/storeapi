import logging

from app.logging_conf import configured_logging

configured_logging()  # ✅ FIRST LINE

from contextlib import asynccontextmanager

import sentry_sdk
from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import FastAPI, HTTPException
from fastapi.exception_handlers import http_exception_handler as fastapi_http_exception_handler

from app.config import config
from app.database import database, engine, metadata
from app.routers.post import router as post_router
from app.routers.upload import router as upload_router
from app.routers.user import router as user_router

logger = logging.getLogger(__name__)

if config.SENTRY_DSN:
    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        traces_sample_rate=1.0,
        send_default_pii=False,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up...")
    metadata.create_all(engine)
    await database.connect()
    yield
    await database.disconnect()


app = FastAPI(lifespan=lifespan)
app.add_middleware(CorrelationIdMiddleware)

app.include_router(post_router)
app.include_router(user_router)
app.include_router(upload_router)


@app.get("/")
async def root():
    return {"status": "ok", "service": "storeapi", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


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


@app.get("/sentry-debug")
async def trigger_error():
    return 1 / 0

