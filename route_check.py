"""Optional, read-only route discovery adapters for this repository.

Start with python route_check.py. The two implementations read the same
allowlisted source files and report the number of FastAPI route decorators.
"""

import ast
import re
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parent
FILES = ("base.py", "server.py")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    prompt: Literal["base.py", "server.py"]


def routes(source):
    return sum(
        1
        for node in ast.walk(ast.parse(source))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        for decorator in node.decorator_list
        if isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Attribute)
        and isinstance(decorator.func.value, ast.Name)
        and decorator.func.value.id == "app"
        and decorator.func.attr in ("get", "post")
    )


def scan(question, count):
    path = ROOT / question.prompt
    calls = [{"tool": "read_source", "args": {"file": question.prompt}}]
    answer = count(path.read_text(encoding="utf8"))
    return {"id": question.id, "calls": calls, "answer": str(answer)}


@app.post("/lines")
def lines(question: Question):
    return scan(
        question,
        lambda source: len(re.findall(r"^@app\.(?:get|post)\(", source, re.MULTILINE)),
    )


@app.post("/syntax")
def syntax(question: Question):
    return scan(question, routes)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8961)
