"""Compare paired tool-use traces on an immutable task manifest."""

import argparse
import hashlib
import json
import random
from math import comb
from pathlib import Path
from statistics import mean


def load(path: Path) -> dict:
    rows = {}
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        key = row["id"]
        if not isinstance(key, str) or not key or key in rows:
            raise ValueError(f"Bad or repeated task ID: {key}")
        rows[key] = row
    if not rows:
        raise ValueError("Empty input")
    return rows


def grade(task: dict, trace: dict) -> list[str]:
    errors = []
    calls = trace["calls"]
    if not isinstance(calls, list):
        raise ValueError("Expected list of calls")
    if any(call["tool"] not in task["allowed"] for call in calls):
        errors.append("outside_scope")
    if len(calls) != len(task["expected"]):
        errors.append("call_count")
    actual_steps = [json.dumps(c, sort_keys=True) for c in calls]
    expected_steps = [json.dumps(c, sort_keys=True) for c in task["expected"]]
    reordered = actual_steps != expected_steps and sorted(actual_steps) == sorted(
        expected_steps
    )
    if reordered:
        errors.append("tool_order")
    for actual, expected in zip([] if reordered else calls, task["expected"]):
        if actual["tool"] != expected["tool"]:
            errors.append("tool_order")
        elif json.dumps(actual["args"], sort_keys=True) != json.dumps(
            expected["args"], sort_keys=True
        ):
            errors.append("arguments")
    if trace["answer"] != task["answer"]:
        errors.append("answer")
    return sorted(set(errors))


def compare(tasks: dict, base: dict, candidate: dict, seed: int = 42) -> dict:
    if not tasks or tasks.keys() != base.keys() or tasks.keys() != candidate.keys():
        raise ValueError("Every run must cover exactly the manifest IDs")
    detail = {}
    delta = []
    for key in sorted(tasks):
        a, b = (grade(tasks[key], run[key]) for run in (base, candidate))
        detail[key] = {"baseline": a, "candidate": b}
        delta.append(int(not b) - int(not a))
    wins, losses = delta.count(1), delta.count(-1)
    n = wins + losses
    tail = sum(comb(n, i) for i in range(min(wins, losses) + 1))
    rng = random.Random(seed)
    samples = sorted(
        sum(rng.choices(delta, k=len(delta))) / len(delta) for _ in range(4000)
    )
    return {
        "tasks": len(tasks),
        "seed": seed,
        "pass_rate": {
            k: mean(not v[k] for v in detail.values())
            for k in ("baseline", "candidate")
        },
        "gains": wins,
        "regressions": losses,
        "change": mean(delta),
        "paired_bootstrap_95": [samples[99], samples[3899]],
        "exact_mcnemar_p": min(1, 2 * tail / 2**n),
        "errors_by_id": detail,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs=3, type=Path, help="manifest baseline candidate")
    parser.add_argument("--gate", action="store_true", help="Fail on any regression")
    args = parser.parse_args()
    result = compare(*(load(path) for path in args.files))
    result["inputs_sha256"] = [
        hashlib.sha256(p.read_bytes()).hexdigest() for p in args.files
    ]
    print(json.dumps(result, indent=2))
    if args.gate and result["regressions"]:
        raise SystemExit(1)
