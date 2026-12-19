"""Bounded paired execution against two operator-configured local adapters."""

import asyncio
import json
import os
from time import perf_counter
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

SIDES = ("baseline", "candidate")


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str = Field(min_length=1, max_length=100)
    args: dict


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=120)
    calls: list[Call] = Field(max_length=100)
    answer: str


def endpoints():
    urls = {}
    for side in SIDES:
        raw = os.getenv("TRACE_" + side.upper(), "")
        try:
            url = urlsplit(raw)
            valid = (
                url.scheme == "http"
                and url.hostname == "127.0.0.1"
                and url.port
                and not url.username
                and not url.password
                and not url.query
                and not url.fragment
                and url.netloc == f"127.0.0.1:{url.port}"
            )
        except ValueError:
            valid = False
        if not valid:
            return {}
        urls[side] = raw
    return urls if len(set(urls.values())) == 2 else {}


async def request_one(client, url, task, side):
    started = perf_counter()
    try:
        async with asyncio.timeout(30):
            async with client.stream(
                "POST",
                url,
                json={"id": task.id, "prompt": task.prompt},
                headers={"Accept-Encoding": "identity"},
            ) as res:
                res.raise_for_status()
                if res.headers.get("content-encoding", "identity") != "identity":
                    raise ValueError("Compressed response")
                body = bytearray()
                async for chunk in res.aiter_raw():
                    if len(body) + len(chunk) > 32768:
                        raise ValueError("Response too large")
                    body.extend(chunk)
                row = Reply.model_validate_json(body)
                if row.id != task.id:
                    raise ValueError("Task ID mismatch")
                json.dumps(row.model_dump(), allow_nan=False)
                return row, round((perf_counter() - started) * 1000, 2)
    except (TimeoutError, httpx.HTTPError, ValueError, RecursionError) as exc:
        raise HTTPException(
            502,
            f"{side} failed on {task.id}. Check response format, ID and endpoint availability. No report saved.",
        ) from exc


async def execute(tasks):
    urls = endpoints()
    if not urls:
        raise HTTPException(
            409, "Configure two different loopback agents before starting."
        )
    rows = {s: [] for s in SIDES}
    timings = {}
    async with httpx.AsyncClient(
        trust_env=False, follow_redirects=False, timeout=30
    ) as client:
        try:
            async with asyncio.timeout(120):
                for task in tasks:
                    pair = await asyncio.gather(
                        *(request_one(client, urls[s], task, s) for s in SIDES),
                        return_exceptions=True,
                    )
                    timings[task.id] = {}
                    for side, outcome in zip(SIDES, pair):
                        if isinstance(outcome, BaseException):
                            raise outcome
                        row, ms = outcome
                        rows[side].append(row)
                        timings[task.id][side] = ms
        except TimeoutError as exc:
            raise HTTPException(
                504, "Two-minute limit reached. No report saved."
            ) from exc
    return rows, timings
