"""Trace comparison and reviewer decisions. One immutable input set per run."""

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from base import app
from evaluate import compare
from live import Call, endpoints, execute
from live import Reply as Trace


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=120)
    expected: list[Call] = Field(max_length=100)
    allowed: list[str]
    answer: str


class LiveTask(Task):
    prompt: str = Field(min_length=1, max_length=8000, pattern=r"\S")


class Capture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    tasks: list[LiveTask] = Field(min_length=1, max_length=25)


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
            query("""CREATE TABLE IF NOT EXISTS trend(
                run TEXT PRIMARY KEY REFERENCES runs(id), manifest TEXT NOT NULL,
                candidate REAL NOT NULL, regressions INTEGER NOT NULL)""")
            query("CREATE INDEX IF NOT EXISTS by_manifest ON trend(manifest)")
            yield query
    finally:
        db.close()


def by_id(rows):
    index = {row.id: row.model_dump() for row in rows}
    if len(index) != len(rows):
        raise ValueError("Repeated task ID")
    return index


def validate_manifest(tasks):
    t = by_id(tasks)
    json.dumps(t, allow_nan=False)
    if any(
        call["tool"] not in task["allowed"]
        for task in t.values()
        for call in task["expected"]
    ):
        raise ValueError("Manifest requires a disallowed tool")
    return t


def store(batch, capture=None):
    t = validate_manifest(batch.tasks)
    a, b = map(by_id, (batch.baseline, batch.candidate))
    body = dict(name=batch.name, tasks=t, baseline=a, candidate=b)
    if capture:
        body["capture"] = capture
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
            for k, n, c in q(
                "SELECT id,name,created FROM runs WHERE id<>? ORDER BY created DESC",
                (LEGACY_DEMO_ID,),
            )
        ]


# Hide the exact run formerly seeded automatically. Preserve its reviews by ID.
LEGACY_DEMO_ID = "7d1b8a6727208210584725198db2b43675a0e7c9d695693da262728c12c1977f"


@app.get("/api/agents")
def configured():
    return {"configured": bool(endpoints())}


@app.post("/api/live")
async def capture_run(data: Capture):
    from starlette.concurrency import run_in_threadpool

    validate_manifest(data.tasks)
    started = datetime.now(timezone.utc).isoformat()
    rows, timings = await execute(data.tasks)
    batch = Batch(name=data.name, tasks=data.tasks, **rows)
    return await run_in_threadpool(
        store, batch, dict(execution=str(uuid4()), started=started, latency_ms=timings)
    )


@app.post("/api/runs")
def create(batch: Batch):
    return store(batch)


@app.get("/api/runs/{key}")
def get(key: str):
    with database() as q:
        row = q("SELECT body,created FROM runs WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown run")
        reviews = {
            task: json.loads(body)
            for task, body in q("SELECT task,body FROM reviews WHERE run=?", (key,))
        }
        return dict(id=key, created=row[1], **json.loads(row[0]), reviews=reviews)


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


def fingerprint(tasks):
    return hashlib.sha256(json.dumps(tasks, sort_keys=True).encode()).hexdigest()


@app.get("/api/runs/{key}/trend")
def trend(key: str):
    """Index old and new immutable runs once, without rewriting their bodies."""
    with database() as q:
        if not q("SELECT 1 FROM runs WHERE id=?", (key,)).fetchone():
            raise HTTPException(404, "Unknown run")
        while True:
            missing = q("""SELECT r.id,r.body FROM runs r
                           LEFT JOIN trend t ON t.run=r.id WHERE t.run IS NULL LIMIT 20""").fetchall()
            if not missing:
                break
            for run, raw in missing:
                item = json.loads(raw)
                metrics = item["report"]
                q("""INSERT INTO trend VALUES(?,?,?,?) ON CONFLICT(run) DO NOTHING""",
                  (run,fingerprint(item["tasks"]),metrics["pass_rate"]["candidate"],metrics["regressions"]))
        return [dict(id=run, name=name, created=date, candidate=score, regressions=losses)
                for run,name,date,score,losses in q("""
                    SELECT r.id,r.name,r.created,t.candidate,t.regressions
                    FROM trend t JOIN runs r ON t.run=r.id
                    WHERE t.manifest=(SELECT manifest FROM trend WHERE run=?) AND r.id<>?
                    ORDER BY r.created DESC, r.id DESC LIMIT 20""", (key,LEGACY_DEMO_ID))]
