from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.db import db
from app.api import feeds, articles, users, themes, favorites
from fastapi.middleware.cors import CORSMiddleware
from app.api import compare


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()

app = FastAPI(title="RSS Aggregator API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(users.router,     prefix="/api/users",     tags=["Users"])
app.include_router(feeds.router,     prefix="/api/feeds",     tags=["Feeds"])
app.include_router(articles.router,  prefix="/api/articles",  tags=["Articles"])
app.include_router(themes.router,    prefix="/api/themes",    tags=["Themes"])
app.include_router(favorites.router, prefix="/api/favorites", tags=["Favorites"])
app.include_router(
    compare.router,
    prefix="/api/compare",
    tags=["Compare"]
)
