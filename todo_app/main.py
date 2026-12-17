import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

DATA = Path(os.getenv("DATA_DIR", Path(__file__).parent / "data"))


def connect():
    db = sqlite3.connect(DATA / "todo.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    return db


@asynccontextmanager
async def lifespan(app):
    DATA.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1))
        )""")
    yield


app = FastAPI(title="Список задач", lifespan=lifespan)


class ItemData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    completed: bool = False


class Item(ItemData):
    id: int


def find(db, item_id):
    row = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Задача не найдена")
    return Item(**dict(row))


@app.post("/items", status_code=201, summary="Создать задачу")
def create(item: ItemData) -> Item:
    with closing(connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO items(title, description, completed) VALUES (?, ?, ?)",
            (item.title, item.description, item.completed),
        )
        return find(db, cursor.lastrowid)


@app.get("/items", summary="Список всех задач")
def list_items() -> list[Item]:
    with closing(connect()) as db:
        return [Item(**dict(row)) for row in db.execute("SELECT * FROM items ORDER BY id")]


@app.get("/items/{item_id}", summary="Найти задачу")
def get_item(item_id: int) -> Item:
    with closing(connect()) as db:
        return find(db, item_id)


@app.put("/items/{item_id}", summary="Заменить задачу")
def update(item_id: int, item: ItemData) -> Item:
    with closing(connect()) as db, db:
        db.execute(
            "UPDATE items SET title=?, description=?, completed=? WHERE id=?",
            (item.title, item.description, item.completed, item_id),
        )
        return find(db, item_id)


@app.delete("/items/{item_id}", status_code=204, summary="Удалить задачу")
def delete(item_id: int):
    with closing(connect()) as db, db:
        if not db.execute("DELETE FROM items WHERE id=?", (item_id,)).rowcount:
            raise HTTPException(404, "Задача не найдена")
    return Response(status_code=204)
