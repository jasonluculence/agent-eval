"""Local decision-only adapters. Never execute the suggested tools."""
from contextlib import asynccontextmanager
from threading import Lock
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from semantic import Router, rank

lock = Lock()


@asynccontextmanager
async def lifespan(app):
    app.state.router = Router()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)


class Query(BaseModel):
    id: str = Field(min_length=1,max_length=120)
    prompt: str = Field(min_length=1,max_length=8000)


def reply(request, key):
    try:
        with lock:
            prediction = rank(app.state.router.scores(request.prompt))
        return dict(id=request.id, calls=[], answer=prediction[key])
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.post("/nearest")
def nearest(request:Query):
    return reply(request,"choice")


@app.post("/guarded")
def guarded(request:Query):
    return reply(request,"route")
