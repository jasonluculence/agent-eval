# Agent evaluation | Paired trace comparison

A release can improve accuracy while breaking a previously successful workflow. Compare two saved runs against the same tasks and surface every transition.

## Reproduce the counterexample

~~~sh
python evaluate.py tasks.jsonl base.jsonl new.jsonl
python evaluate.py tasks.jsonl base.jsonl new.jsonl --gate
~~~

The second command intentionally exits 1. In [the sample report](example.json), 2/4 tasks pass in the baseline and 3/4 in the candidate. Two tasks improve. The candidate reverses the required calls on **pair** despite returning the correct final answer. The strict gate blocks any newly failing task, even if other tasks improved.

## Data contract

Use one JSON object per line. See [tasks](tasks.jsonl), [baseline](base.jsonl) and [candidate](new.jsonl). IDs are unique nonempty strings. Supply ordered expected calls with tool and args, an allowed tool list and a reference answer. Traces contain id, calls and answer. Inputs must share exactly the same IDs. Argument object key order is ignored. Additional calls fail even when their tool is allowed.

~~~mermaid
flowchart TD
 M[Task manifest] --> V[Check ID coverage]
 A[Baseline traces] --> V
 B[Candidate traces] --> V
 V --> G[Grade each pair]
 G --> D[Regression list]
 G --> S[Resample paired differences]
 D --> R[JSON report and exit code]
 S --> R
~~~

## Statistical choices

Resampling the same task on both sides preserves task difficulty. The interval uses 4,000 paired bootstrap draws seeded at 42. The two-sided exact McNemar test counts only discordant pairs under an equal-direction null. Here p = 1 and the descriptive interval spans −50 to +100 percentage points. Four invented examples cannot establish a model improvement.

Use independent tasks. Repeated traces of one prompt require grouped resampling. This implementation assumes well-formed nested records and strict reference paths. Alternative valid plans can fail. It evaluates recorded behavior only. Keep raw traces outside version control and remove identifiers before sharing.

## Verification

Use Python 3.12–3.14 and the standard library. From the repository root run `python -m unittest discover -v`. The GitHub Actions workflow targets Python 3.12 and 3.14 on Ubuntu.
