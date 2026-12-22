import unittest
from semantic import rank


class Routing(unittest.TestCase):
    def test_order_and_ambiguity(self):
        for a,b in [(.8,.7),(.7,.7),(.45,.42),(.3,.12)]:
            self.assertEqual(rank({"x":a,"y":b}),rank({"y":b,"x":a}))
        self.assertEqual(rank({"a":.74,"b":.74})["route"],"review")
        self.assertEqual(rank({"a":.74,"b":.71})["route"],"review")
        self.assertEqual(rank({"a":.34,"b":.01})["route"],"review")
        self.assertEqual(rank({"a":.93,"b":.65})["route"],"a")

    def test_invalid(self):
        for scores in ({"only":1},{"a":.1,"b":float("nan")}):
            with self.assertRaises(ValueError):
                rank(scores)

    def test_saved_predictions(self):
        import json
        from pathlib import Path
        data=json.loads(Path("results/reliability.json").read_text())
        self.assertEqual(len(data["records"]),160)
        for record in data["records"]:
            pairs=list(record["scores"].items())
            for n in range(6):
                output=rank(dict(pairs[n:]+pairs[:n]))
                self.assertEqual(output["choice"],record["choice"])
                self.assertEqual(output["route"],record["route"])

    def test_http_contract(self):
        from fastapi.testclient import TestClient
        from unittest.mock import patch
        from routing_adapter import app
        with patch("routing_adapter.Router") as model, TestClient(app) as client:
            model.return_value.scores.return_value={"a":.6,"b":.58}
            request={"id":"1","prompt":"test"}
            self.assertEqual(client.post("/nearest",json=request).json()["answer"],"a")
            self.assertEqual(client.post("/guarded",json=request).json(),dict(id="1",calls=[],answer="review"))
