import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from server import app


class Api(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.dict(os.environ, APP_DB=tmp.name + "/test.db"))
        self.client = TestClient(app)
        self.batch = {
            k: list(map(json.loads, Path(path).read_text().splitlines()))
            for k, path in zip(
                ("tasks", "baseline", "candidate"),
                ("tasks.jsonl", "base.jsonl", "new.jsonl"),
            )
        }
        self.batch["name"] = "test"
        self.key = self.client.post("/api/runs", json=self.batch).json()
        self.url = "/api/runs/" + self.key

    def test_repeat(self):
        self.assertEqual(
            self.key, self.client.post("/api/runs", json=self.batch).json()
        )
        self.assertEqual(self.client.get(self.url).json()["report"]["regressions"], 1)

    def test_review(self):
        note = dict(task="pair", decision="blocked", reason="Wrong order")
        self.assertEqual(
            self.client.post(self.url + "/reviews", json=note).status_code, 200
        )
        self.assertEqual(self.client.get(self.url).json()["reviews"]["pair"], note)
        self.assertEqual(
            self.client.post(
                self.url + "/reviews", json=dict(note, task="missing")
            ).status_code,
            404,
        )

    def test_invalid(self):
        self.assertEqual(self.client.post("/api/runs", json={}).status_code, 422)
        self.assertEqual(
            self.client.post(
                "/api/runs",
                json=self.batch,
                headers={"origin": "https://other.example"},
            ).status_code,
            403,
        )

    def test_duplicate(self):
        data = self.client.get(self.url).json()
        batch = {k: list(data[k].values()) for k in ("tasks", "baseline", "candidate")}
        batch["tasks"] *= 2
        self.assertEqual(
            self.client.post(
                "/api/runs", json=dict(batch, name="duplicates")
            ).status_code,
            400,
        )
