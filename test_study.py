from pathlib import Path
import json
import unittest
from evaluate import load, compare


class Study(unittest.TestCase):
    def test_replay(self):
        saved=json.loads(Path("results/routing.json").read_text())
        tasks,a,b=(load(Path("results")/(name+".jsonl")) for name in ("tasks","baseline","candidate"))
        self.assertEqual(len(tasks),120)
        for key,request,truth,base,candidate in saved["rows"]:
            self.assertTrue(request.endswith("#"+key.split("-")[-1]))
            self.assertEqual((tasks[key]["answer"],a[key]["answer"],b[key]["answer"]),(truth,base,candidate))
        report=compare(tasks,a,b)
        report.pop("errors_by_id")
        self.assertEqual(report,saved["summary"])

    def test_route_references_match_current_source(self):
        from route_check import routes
        for task in load(Path("routes.jsonl")).values():
            source=Path(task["prompt"]).read_text()
            self.assertEqual(str(routes(source)),task["answer"])
