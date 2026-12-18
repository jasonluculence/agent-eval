"""Trace comparison and reviewer decisions. One immutable input set per run."""

import hashlib, json, os, sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict
from base import app, ROOT
from evaluate import compare


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str = Field(min_length=1, max_length=100)
    args: dict


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=120)
    expected: list[Call] = Field(max_length=100)
    allowed: list[str]
    answer: str


class Trace(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=120)
    calls: list[Call] = Field(max_length=100)
    answer: str


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    tasks: list[Task] = Field(min_length=1, max_length=1000)
    baseline: list[Trace] = Field(min_length=1, max_length=1000)
    candidate: list[Trace] = Field(min_length=1, max_length=1000)


class Note(BaseModel):
    task: str
    decision: str = Field(pattern="^(accepted|blocked|investigate)$")
    reason: str = Field(min_length=1, max_length=800, pattern=r"\S")


@contextmanager
def database():
    dsn = os.getenv("DATABASE_URL")
    if dsn:
        import psycopg

        db = psycopg.connect(dsn)
    else:
        path = Path(os.getenv("APP_DB", "local/trace.db"))
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=10)

    def query(sql, params=()):
        return db.execute(sql.replace("?", "%s") if dsn else sql, params)

    try:
        with db:
            query(
                "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, name TEXT, created TEXT, body TEXT)"
            )
            query(
                "CREATE TABLE IF NOT EXISTS reviews (run TEXT REFERENCES runs(id), task TEXT, body TEXT, PRIMARY KEY(run,task))"
            )
            yield query
    finally:
        db.close()


def by_id(rows):
    index = {row.id: row.model_dump() for row in rows}
    if len(index) != len(rows):
        raise ValueError("Repeated task ID")
    return index


def store(batch):
    t, a, b = map(by_id, (batch.tasks, batch.baseline, batch.candidate))
    if any(
        call["tool"] not in task["allowed"]
        for task in t.values()
        for call in task["expected"]
    ):
        raise ValueError("Manifest requires a disallowed tool")
    body = dict(name=batch.name, tasks=t, baseline=a, candidate=b)
    key = hashlib.sha256(
        json.dumps(body, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    with database() as q:
        if q("SELECT 1 FROM runs WHERE id=?", (key,)).fetchone():
            return key
    body["report"] = compare(t, a, b)
    with database() as q:
        q(
            "INSERT INTO runs VALUES(?,?,?,?) ON CONFLICT(id) DO NOTHING",
            (key, batch.name, datetime.now(timezone.utc).isoformat(), json.dumps(body)),
        )
    return key


@app.get("/api/runs")
def runs():
    with database() as q:
        return [
            dict(id=k, name=n, created=c)
            for k, n, c in q("SELECT id,name,created FROM runs ORDER BY created DESC")
        ]


@app.post("/api/demo")
def demo():
    def read(name):
        return list(map(json.loads, (ROOT / name).read_text().splitlines()))

    return store(
        Batch(
            name="Tool ordering · sample",
            tasks=read("tasks.jsonl"),
            baseline=read("base.jsonl"),
            candidate=read("new.jsonl"),
        )
    )


@app.post("/api/runs")
def create(batch: Batch):
    return store(batch)


@app.get("/api/runs/{key}")
def get(key: str):
    with database() as q:
        row = q("SELECT body FROM runs WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown run")
        reviews = {
            task: json.loads(body)
            for task, body in q("SELECT task,body FROM reviews WHERE run=?", (key,))
        }
        return dict(id=key, **json.loads(row[0]), reviews=reviews)


@app.post("/api/runs/{key}/reviews")
def review(key: str, note: Note):
    if note.task not in get(key)["tasks"]:
        raise HTTPException(404, "Unknown task")
    with database() as q:
        q(
            "INSERT INTO reviews VALUES(?,?,?) ON CONFLICT(run,task) DO UPDATE SET body=excluded.body",
            (key, note.task, note.model_dump_json()),
        )
    return get(key)
