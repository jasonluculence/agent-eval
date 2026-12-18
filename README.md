# Trace

Find a broken tool sequence even when the overall pass rate improves. Compare two sets of recorded agent calls, inspect the exact arguments and save a review decision without changing the scores.

**Try it.** Open the sample, select **pair** and compare the lookup order. Both answers are correct. Only the baseline follows the reference plan. Mark it blocked, reload, then export the report. Select **New comparison** to import the three JSONL fixtures below or your own traces.

The React client submits validated records to FastAPI. The server hashes normalized input and the run name for idempotency, computes the paired statistics once and stores the report. A review replaces the previous decision for that task. Reimporting an identical run reuses its reviews. Each import is limited to 1,000 tasks and 2 MB.

SQLite defaults to `local/trace.db`. Set `DATABASE_URL` to a dedicated PostgreSQL connection string before starting the API to use Postgres instead. Tables initialize on first use. CI checks both stores. Data does not migrate between them automatically. A remote database will receive the imported traces.

![Desktop view using example data](preview.png)

## Run locally

Use Python 3.14 and Node 24. Run these commands from the repository root in an activated virtual environment.

~~~sh
python -m pip install -r requirements.txt
npm ci
npm run build
python -m uvicorn server:app --host 127.0.0.1 --port 8000
~~~

Open [the workspace](http://127.0.0.1:8000). The web UI is for one trusted local operator. Keep it bound to loopback. There is no login or tenant isolation. Use synthetic or redacted inputs. Exports may contain everything you imported.

## Verify

~~~sh
python -m unittest discover -v
npx playwright install chromium
npm test
~~~

CI builds the TypeScript client, runs API and domain tests and exercises the browser flow against a separate local server. The CLI below can also run with the Python standard library alone.

## Under the hood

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
