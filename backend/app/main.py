from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from prisma.errors import PrismaError

from app.core.cache import close_cache
from app.core.logging_config import configure_logging
from app.core.request_logging import RequestLoggingMiddleware
from app.db import db
from app.api import (
    auth,
    articles,
    comparison,
    events,
    favorites,
    feeds,
    notifications,
    system,
    themes,
    users,
)

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await db.connect()
    except Exception:
        logger.exception("Database connection failed during API startup")
        raise
    try:
        yield
    finally:
        try:
            await db.disconnect()
        except Exception:
            logger.exception("Database disconnection failed during API shutdown")
            raise
        finally:
            await close_cache()


app = FastAPI(title="RSS Aggregator API", lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware)


@app.exception_handler(PrismaError)
async def handle_database_error(request: Request, exc: PrismaError):
    logger.error(
        "Database operation failed: %s",
        type(exc).__name__,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Database operation failed"},
        headers={"X-Request-ID": request.state.request_id},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.error(
        "Unhandled request error: %s",
        type(exc).__name__,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"},
        headers={"X-Request-ID": request.state.request_id},
    )


app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(feeds.router, prefix="/api/sources", tags=["Sources"])
app.include_router(articles.router, prefix="/api/articles", tags=["Articles"])
app.include_router(themes.router, prefix="/api/themes", tags=["Themes"])
app.include_router(favorites.router, prefix="/api/favorites", tags=["Favorites"])
app.include_router(
    notifications.router, prefix="/api/notifications", tags=["Notifications"]
)
app.include_router(
    comparison.router,
    prefix="/api/comparison",
    tags=["Comparison"],
)
app.include_router(
    events.router,
    prefix="/api/events",
    tags=["News Events"],
)
app.include_router(system.router, prefix="/api", tags=["System"])
