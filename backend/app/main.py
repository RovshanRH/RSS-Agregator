from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.db import db
from app.api import feeds, articles, users, themes, favorites

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()

app = FastAPI(title="RSS Aggregator API", lifespan=lifespan)
app.include_router(users.router,     prefix="/api/users",     tags=["Users"])
app.include_router(feeds.router,     prefix="/api/feeds",     tags=["Feeds"])
app.include_router(articles.router,  prefix="/api/articles",  tags=["Articles"])
app.include_router(themes.router,    prefix="/api/themes",    tags=["Themes"])
app.include_router(favorites.router, prefix="/api/favorites", tags=["Favorites"])