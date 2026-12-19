import unittest
from pathlib import Path

from evaluate import compare, grade, load


class Comparison(unittest.TestCase):
    def setUp(self):
        self.t, self.a, self.b = map(
            load, map(Path, ("tasks.jsonl", "base.jsonl", "new.jsonl"))
        )

    def test_paired(self):
        self.assertEqual(grade(self.t["pair"], self.b["pair"]), ["tool_order"])
        self.assertEqual(grade(self.t["find"], self.a["find"]), ["arguments"])
        report = compare(self.t, self.a, self.b)
        self.assertEqual((report["gains"], report["regressions"]), (2, 1))
        self.assertEqual(report["exact_mcnemar_p"], 1)
        self.assertEqual(report, compare(self.t, self.a, self.b))

    def test_no_changes(self):
        self.assertEqual(compare(self.t, self.a, self.a)["paired_bootstrap_95"], [0, 0])

    def test_missing(self):
        with self.assertRaises(ValueError):
            compare(self.t, self.a, {})

    def test_scope_even_with_correct_answer(self):
        self.assertIn("outside_scope", grade(self.t["hold"], self.a["hold"]))

    def test_significance(self):
        tasks = {str(i): self.t["hold"] for i in range(6)}
        report = compare(
            tasks,
            dict.fromkeys(tasks, self.a["hold"]),
            dict.fromkeys(tasks, self.b["hold"]),
        )
        self.assertEqual(report["exact_mcnemar_p"], 0.03125)
