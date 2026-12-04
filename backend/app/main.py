from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.db import db
from app.api import (
    auth,
    articles,
    favorites,
    feeds,
    notifications,
    system,
    themes,
    users,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()


app = FastAPI(title="RSS Aggregator API", lifespan=lifespan)
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(feeds.router, prefix="/api/sources", tags=["Sources"])
app.include_router(articles.router, prefix="/api/articles", tags=["Articles"])
app.include_router(themes.router, prefix="/api/themes", tags=["Themes"])
app.include_router(favorites.router, prefix="/api/favorites", tags=["Favorites"])
app.include_router(
    notifications.router, prefix="/api/notifications", tags=["Notifications"]
)
app.include_router(system.router, prefix="/api", tags=["System"])
