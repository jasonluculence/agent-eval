import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from route_check import Question, lines, syntax
from server import app


class Live(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.received = []
        received = self.received

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                received.append(req)
                question = Question(**req)
                data = (lines if self.path == "/lines" else syntax)(question)
                if self.path == "/wrong":
                    data["id"] = "other"
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.03}
        )
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url = "http://127.0.0.1:" + str(server.server_port)
        self.enterContext(
            patch.dict(
                os.environ,
                DATABASE_URL="",
                APP_DB=tmp.name + "/db",
                TRACE_BASELINE=self.url + "/lines",
                TRACE_CANDIDATE=self.url + "/syntax",
            )
        )
        self.client = TestClient(app)
        self.batch = {
            "name": "Route inventory",
            "tasks": list(
                map(json.loads, Path("routes.jsonl").read_text().splitlines())
            ),
        }

    def test_empty_and_capture(self):
        self.assertEqual(self.client.get("/api/runs").json(), [])
        self.assertEqual(self.client.post("/api/demo", json={}).status_code, 404)
        first = self.client.post("/api/live", json=self.batch)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(len(self.received), 4)
        self.assertTrue(all(set(row) == {"id", "prompt"} for row in self.received))
        report = self.client.get("/api/runs/" + first.json()).json()
        self.assertEqual(
            report["report"]["pass_rate"], {"baseline": 1.0, "candidate": 1.0}
        )
        self.assertEqual(report["tasks"]["service"]["prompt"], "server.py")
        self.assertGreater(report["capture"]["latency_ms"]["service"]["baseline"], 0)
        self.assertNotEqual(
            first.json(), self.client.post("/api/live", json=self.batch).json()
        )

    def test_invalid_before_execution(self):
        self.batch["tasks"] *= 2
        self.assertEqual(
            self.client.post("/api/live", json=self.batch).status_code, 400
        )
        self.assertFalse(self.received)

    def test_failed_pair_never_stored(self):
        with patch.dict(os.environ, TRACE_CANDIDATE=self.url + "/wrong"):
            self.assertEqual(
                self.client.post("/api/live", json=self.batch).status_code, 502
            )
        self.assertEqual(self.client.get("/api/runs").json(), [])

    def test_unconfigured(self):
        with patch.dict(os.environ, TRACE_BASELINE="https://example.org"):
            self.assertEqual(
                self.client.post("/api/live", json=self.batch).status_code, 409
            )
        self.assertFalse(self.received)
