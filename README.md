# Trace

Run two versions of a tool-using agent against the same tasks. Inspect the calls and response times behind a score change, record review decisions and export the evidence.

A new workspace starts empty. **Live run** executes two configured HTTP adapters. **Import traces** evaluates existing JSONL logs without contacting an agent. A review changes the decision attached to a task, never its measured result.

![A live local comparison of two route discovery algorithms](preview.png)

The screenshot shows a real local run of the two source inspection programs below. Timing includes HTTP overhead. These programs use Python parsing, not a language model. The two checks verify integration and do not establish a model benchmark.

## Routing without menu positions

The [original rotation experiment](https://github.com/jasonluculence/jasonluculence/tree/independent-recheck-dec21/evidence) exposed how often the model picked the first letter. A second router embeds the request and each tool description independently using a pinned MiniLM encoder. It strips trailing reference tags and compares normalized embeddings using cosine similarity. It returns **review** for scores below 0.35 or a lead below 0.06. Those are heuristics, not calibrated probabilities. No action is executed.

| Requests | Correct nearest | Correct after deferrals | Deferred | Wrong suggestions |
|---|---:|---:|---:|---:|
| Original 120 | 112 | 100 | 20 | 0 |
| 30 additional in-scope | 26 | 18 | 11 | 1 |
| 10 outside scope | — | — | 9 | 1 |

The 120 cases reuse 30 phrasings with different IDs. The other 40 are newly authored probes. None of these are customer data. The additional mistakes were a lost sales slip and a subscription cancellation, both routed to refund. Keep consequential actions under human review. Each of six cyclic orderings produced the same ranking decision for every input. This tests the ranking function on cached independent scores. It does not improve the original language model itself.

[Raw measurements](results/reliability.json) · [measurement job](https://github.com/jasonluculence/agent-eval/actions/runs/50982321629) · [source](https://github.com/jasonluculence/agent-eval/tree/bd75506ef25a85fc3cb73790d8183bf29c5f5bd7)

### Try the two local policies

Use a separate Python 3.11 environment for the adapter. The first start downloads the pinned public weights to .weights. Text stays on the machine. Keep requests within 256 tokens.

~~~sh
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install transformers==4.56.2 requests==2.32.5 fastapi uvicorn httpx
python -m uvicorn routing_adapter:app --host 127.0.0.1 --port 8962
~~~

In the Trace API environment set `TRACE_BASELINE=http://127.0.0.1:8962/nearest` and `TRACE_CANDIDATE=http://127.0.0.1:8962/guarded`. Restart the API, then use **Live run** for [part one](routing/challenge-1.jsonl) and [part two](routing/challenge-2.jsonl). A deferral on an in-scope task counts as a miss for exact accuracy. Out-of-scope requests expect review. Run `python semantic_study.py` to regenerate the score file and `python verify_adapter.py` to check all 320 responses against the recorded results.

## Does describing the tools improve routing?

I tested a six-way support router using SmolLM2-135M-Instruct on CPU. The baseline showed tool names. The candidate added a short description to each name. The model picked the highest scoring next token among A through F. The harness supplied the reference ID as an argument after selection. This measures constrained classification only. No external tools were executed.

| Measure | Names | Names and descriptions |
|---|---:|---:|
| Correct routes | 20 / 120 | 23 / 120 |
| Accuracy | 16.7% | 19.2% |
| Times the first option was chosen | 116 | 73 |

Eight cases improved and five regressed. The strict gate would block the change. The biggest finding was concentration on the first option. The candidate never chose invoice, refund or calendar. Before using this router I would rotate the menu order, test independent requests and compare against a stronger model.

The 120 inputs cover six intents, five phrasings per intent and four reference IDs. This is a balanced synthetic suite with repeated wording. Treat the task-level bootstrap and McNemar statistics as descriptive only. They do not establish an improvement. The exact inputs, predictions and CPU environment are in [routing.json](results/routing.json) from [the measurement run](https://github.com/jasonluculence/agent-eval/actions/runs/50867890859).

Import [tasks](results/tasks.jsonl), [baseline](results/baseline.jsonl) and [candidate](results/candidate.jsonl) to inspect the failures. To reproduce the score, run `python evaluate.py results/tasks.jsonl results/baseline.jsonl results/candidate.jsonl`. Use the manual Checks workflow to repeat model inference at the recorded revision. Push and pull request checks replay the saved predictions offline.

Open **Same task manifest** to compare the latest 20 runs with identical normalized reference records. Each regression count uses that run's own baseline. The first history request indexes existing reports. Tool descriptions, model versions and decoding settings belong in the run name or experiment notes. Identical references alone cannot guarantee equivalent conditions.

## Run locally

Use Python 3.14 and Node 24. Run these commands from the repository root in an activated virtual environment.

~~~sh
python -m pip install -r requirements.txt
npm ci
npm run build
python -m uvicorn server:app --host 127.0.0.1 --port 8000
~~~

Open [the workspace](http://127.0.0.1:8000). The web UI is for one trusted local operator. Keep it bound to loopback. There is no login or tenant isolation. Use synthetic or redacted inputs. Exports may contain everything you imported.

## Capture a live run

For a reproducible first run, use a second terminal in the same environment to run `python route_check.py`. The bundled adapters count GET and POST decorators in two allowlisted source files using line matching and Python syntax trees. They read the files at request time. Set the following variables **before** starting or restarting the Trace API.

~~~sh
export TRACE_BASELINE=http://127.0.0.1:8961/lines
export TRACE_CANDIDATE=http://127.0.0.1:8961/syntax
python -m uvicorn server:app --host 127.0.0.1 --port 8000
~~~

In PowerShell use `$env:TRACE_BASELINE='http://127.0.0.1:8961/lines'` and `$env:TRACE_CANDIDATE='http://127.0.0.1:8961/syntax'` instead of the two export commands.

Choose **Live run**, give it a name and upload [routes.jsonl](routes.jsonl). Run the comparison and inspect each reported call. If you add a route, review and update the reference count separately.

### Connect your own agents

Replace the two URLs with distinct, trusted loopback adapters. Each must accept a JSON POST. For a live task the manifest adds a nonempty `prompt` to the reference schema below. Trace sends only the ID and prompt.

~~~json
{"id":"service","prompt":"server.py"}
~~~

Return a matching ID, ordered tool calls and a string answer.

~~~json
{"id":"service","calls":[{"tool":"read_source","args":{"file":"server.py"}}],"answer":"7"}
~~~

- Trace accepts HTTP on 127.0.0.1 with an explicit port. The UI cannot override addresses. Redirects and environment proxies are disabled for these requests. Model credentials belong in your adapter. Your adapter controls any onward requests, charges and tool effects.
- Calls run concurrently within a pair and sequentially across tasks. Limits are 25 tasks, 30 seconds per request, 32 KiB per reply and 120 seconds per batch. A failure aborts storage. Already executed tools cannot be rolled back. Use isolated, read-only tools.
- Each successful execution has a new ID, UTC start time and per-task latency in milliseconds. Reviews attach to that run. Recorded calls are self-reported by the adapters. Use independent instrumentation if verification matters.

## Storage and imports

SQLite defaults to `local/trace.db`. Set `DATABASE_URL` to a dedicated PostgreSQL connection string before starting the API to use Postgres instead. CI tests both. Inputs, prompts and reviews are stored in the selected database. Exports include the recorded data. A remote database receives that data.

Imports support up to 1,000 tasks and a combined 2 MB request. Reimporting identical normalized traces with the same name reuses the previous report and reviews. The former automatically seeded example is excluded from history without deleting it. An existing review remains accessible at `GET /api/runs/{id}`.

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

The second command intentionally exits 1. In [the CLI test fixture](example.json), 2/4 tasks pass in the baseline and 3/4 in the candidate. Two tasks improve. The candidate reverses the required calls on **pair** despite returning the correct final answer. The strict gate blocks any newly failing task, even if other tasks improved.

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

Use independent tasks. Repeated traces of one prompt require grouped resampling. This implementation assumes well-formed nested records and strict reference paths. Alternative valid plans can fail. The grader compares the supplied traces and exact reference values. Keep raw traces outside version control and remove identifiers before sharing.
