import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

DATA = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data"))


def connect():
    db = sqlite3.connect(DATA / "links.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    return db


@asynccontextmanager
async def lifespan(app):
    DATA.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS links (
            short_id TEXT PRIMARY KEY,
            full_url TEXT NOT NULL,
            clicks INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
    yield


app = FastAPI(title="Короткие ссылки", lifespan=lifespan)


class LinkInput(BaseModel):
    url: HttpUrl


class ShortLink(BaseModel):
    short_id: str
    short_url: str


class Stats(BaseModel):
    short_id: str
    full_url: str
    clicks: int
    created_at: str


def find(db, short_id):
    row = db.execute("SELECT * FROM links WHERE short_id=?", (short_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Ссылка не найдена")
    return row


@app.post("/shorten", status_code=201, summary="Сократить URL")
def shorten(link: LinkInput, request: Request) -> ShortLink:
    with closing(connect()) as db, db:
        for _ in range(5):
            key = secrets.token_urlsafe(6)
            result = db.execute(
                "INSERT INTO links(short_id, full_url) VALUES (?, ?) ON CONFLICT(short_id) DO NOTHING",
                (key, str(link.url)),
            )
            if result.rowcount:
                url = request.url_for("redirect", short_id=key)
                return ShortLink(short_id=key, short_url=str(url))
    raise HTTPException(503, "Не удалось выделить идентификатор")


@app.get("/stats/{short_id}", summary="Показать адрес и число переходов")
def stats(short_id: str) -> Stats:
    with closing(connect()) as db:
        return Stats(**dict(find(db, short_id)))


@app.get("/{short_id}", status_code=307, response_class=RedirectResponse, summary="Перейти по ссылке")
def redirect(short_id: str):
    with closing(connect()) as db, db:
        db.execute("UPDATE links SET clicks=clicks+1 WHERE short_id=?", (short_id,))
        return RedirectResponse(find(db, short_id)["full_url"])
