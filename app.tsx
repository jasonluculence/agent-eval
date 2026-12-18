import React, { useState as state, useEffect, useRef } from "react";
import { Shell, api, read, Export, start, Metric } from "./common";
import {
  GitCompareArrows,
  Plus,
  ArrowRight,
  ShieldAlert,
  CheckCircle2,
} from "lucide-react";

type Call = { tool: string; args: object };
type Row = { answer: string; calls: Call[] };
type Note = { decision: string; reason: string };
type Run = {
  name: string;
  id: string;
  tasks: Record<
    string,
    { expected: Call[]; answer: string; allowed: string[] }
  >;
  baseline: Record<string, Row>;
  candidate: Record<string, Row>;
  reviews: Record<string, Note>;
  report: {
    tasks: number;
    gains: number;
    regressions: number;
    pass_rate: { baseline: number; candidate: number };
    paired_bootstrap_95: number[];
    exact_mcnemar_p: number;
    errors_by_id: Record<string, { baseline: string[]; candidate: string[] }>;
  };
};
const pct = (x: number) => +(x * 100).toFixed(1) + "%";
function App() {
  const [list, setList] = state<{ id: string; name: string }[]>([]),
    [run, setRun] = state<Run>(),
    [task, pick] = state(""),
    [filter, setFilter] = state("All"),
    [error, fail] = state(""),
    [busy, lock] = state(false),
    [saved, setSaved] = state(false);
  const dialog = useRef<HTMLDialogElement>(null);
  async function load(key?: string, batch?: object) {
    lock(true);
    fail("");
    try {
      if (batch) key = await api<string>("runs", batch);
      let items = await api<typeof list>("runs");
      if (!items.length || key === "demo") {
        key = await api<string>("demo", {});
        items = await api<typeof list>("runs");
      }
      const r = await api<Run>("runs/" + (key || items[0].id));
      setList(items);
      setRun(r);
      setFilter("All");
      setSaved(false);
      pick(
        Object.keys(r.tasks).sort((a, b) => priority(r, a) - priority(r, b))[0],
      );
      dialog.current?.close();
    } catch (e) {
      fail(String(e));
    } finally {
      lock(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  async function upload(form: HTMLFormElement) {
    const data = new FormData(form);
    try {
      const body: Record<string, unknown> = { name: data.get("name") };
      for (const k of ["tasks", "baseline", "candidate"]) {
        const raw = await read(data.get(k) as File);
        body[k] = raw
          .trim()
          .split(/\r?\n/)
          .map((line, i) => {
            try {
              return JSON.parse(line);
            } catch {
              throw Error(k + " line " + (i + 1) + " is invalid JSON");
            }
          });
      }
      await load(undefined, body);
    } catch (e) {
      fail(String(e));
    }
  }
  function priority(r: Run, k: string) {
    const x = r.report.errors_by_id[k];
    return x.candidate.length
      ? x.baseline.length
        ? 1
        : 0
      : x.baseline.length
        ? 2
        : 3;
  }
  const kinds = ["Regression", "Still failing", "Improved", "Stable"];
  const report = run?.report;
  const keys = run
    ? Object.keys(run.tasks).sort((a, b) => priority(run, a) - priority(run, b))
    : [];
  const visible = keys.filter(
    (k) => filter === "All" || kinds[priority(run!, k)] === filter,
  );
  const selected = visible.includes(task) ? task : visible[0];
  const change = report
    ? report.pass_rate.candidate - report.pass_rate.baseline
    : 0;
  return (
    <Shell
      name="Trace"
      area="Run comparison"
      icon={<GitCompareArrows />}
      error={error}
      actions={
        <>
          <button onClick={() => load("demo")} disabled={busy}>
            Sample
          </button>
          <button
            className="primary"
            disabled={busy}
            onClick={() => {
              fail("");
              dialog.current?.showModal();
            }}
          >
            <Plus size={16} />
            New comparison
          </button>
        </>
      }
    >
      <dialog ref={dialog}>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            void upload(e.currentTarget);
          }}
        >
          <h2>Compare JSONL traces</h2>
          <p>
            Use matching IDs across all three files. Up to 1,000 tasks and 2 MB
            combined. Use redacted data only.
          </p>
          <label>
            Run name
            <input name="name" required maxLength={80} />
          </label>
          {["tasks", "baseline", "candidate"].map((k) => (
            <label key={k}>
              {k}
              <input type="file" name={k} required />
            </label>
          ))}
          {error && <p role="alert">{error}</p>}
          <div className="row">
            <button
              type="button"
              onClick={() => {
                dialog.current?.close();
                fail("");
              }}
            >
              Cancel
            </button>
            <button className="primary" disabled={busy}>
              Compare
            </button>
          </div>
        </form>
      </dialog>
      {run && report ? (
        <>
          <div className="row">
            <div>
              <small>Evaluation runs / {run.id.slice(0, 8)}</small>
              <h1>{run.name}</h1>
              <p>Paired comparison across {report.tasks} tasks</p>
            </div>
            <div className="end">
              <select
                aria-label="Run history"
                value={run.id}
                onChange={(e) => load(e.target.value)}
                disabled={busy}
              >
                {list.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.name} · {i.id.slice(0, 6)}
                  </option>
                ))}
              </select>
              <Export file="trace.json" data={run} />
            </div>
          </div>
          <div className="grid">
            <Metric
              label="Pass rate"
              value={
                <>
                  {pct(report.pass_rate.baseline)} <ArrowRight size={20} />{" "}
                  {pct(report.pass_rate.candidate)}
                </>
              }
              sub={
                (change > 0 ? "+" : "") +
                Number((change * 100).toFixed(2)) +
                " percentage points"
              }
            />
            <Metric
              label="Improved"
              value={
                <span className="ok" style={{ fontSize: "inherit" }}>
                  {report.gains}
                </span>
              }
              sub="Newly passing tasks"
            />
            <Metric
              label="Regressions"
              value={
                <span
                  className={report.regressions ? "bad" : ""}
                  style={{ fontSize: "inherit" }}
                >
                  {report.regressions}
                </span>
              }
              sub={
                report.regressions ? "Strict gate blocked" : "Strict gate clear"
              }
            />
            <Metric
              label="95% paired interval"
              value={report.paired_bootstrap_95.map(pct).join(" … ")}
              sub={"Exact McNemar p = " + report.exact_mcnemar_p.toPrecision(3)}
            />
          </div>
          <div
            className="split"
            style={{
              gridTemplateColumns:
                "repeat(auto-fit,minmax(min(100%,410px),1fr))",
            }}
          >
            <article>
              <div className="pad row">
                <h2>Task outcomes</h2>
                <select
                  aria-label="Outcome"
                  className="end"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  {["All", ...kinds].map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
              </div>
              <div className="scroll" style={{ maxHeight: 600 }}>
                {visible.map((k) => {
                  const v = priority(run, k);
                  return (
                    <div className="line row" key={k}>
                      <button
                        className={k === selected ? "selected" : ""}
                        onClick={() => {
                          pick(k);
                          setSaved(false);
                        }}
                      >
                        {k}
                      </button>
                      {Object.hasOwn(run.reviews, k) && (
                        <small>{run.reviews[k].decision}</small>
                      )}
                      <span
                        className={
                          "end tag " + (v < 2 ? "bad" : v === 2 ? "ok" : "")
                        }
                      >
                        {v === 0 ? (
                          <ShieldAlert size={14} />
                        ) : v === 2 ? (
                          <CheckCircle2 size={14} />
                        ) : null}
                        {kinds[v]}
                      </span>
                    </div>
                  );
                })}
              </div>
              {!visible.length && <p className="pad">No matching tasks.</p>}
              <p className="line">
                The gate flags any newly failing task. Reviews never change the
                underlying score.
              </p>
            </article>
            {selected && (
              <aside className="stack" key={run.id + selected}>
                <h2>Trace · {selected}</h2>
                <div>
                  <small>Expected order</small>
                  <pre>
                    {run.tasks[selected].expected
                      .map((c) => c.tool + " " + JSON.stringify(c.args))
                      .join(" → ") || "No calls"}
                    {"\n"}Answer · {run.tasks[selected].answer}
                    {"\n"}Allowed ·{" "}
                    {run.tasks[selected].allowed.join(", ") || "None"}
                  </pre>
                </div>
                <div className="pair">
                  {(["baseline", "candidate"] as const).map((k) => (
                    <div key={k} className="stack">
                      <small>{k}</small>
                      <pre>
                        {run[k][selected].calls
                          .map(
                            (c, i) =>
                              i +
                              1 +
                              ". " +
                              c.tool +
                              " " +
                              JSON.stringify(c.args),
                          )
                          .join("\n") || "No calls"}
                        {"\n"}Answer · {run[k][selected].answer}
                      </pre>
                      <b
                        className={
                          report.errors_by_id[selected][k].length ? "bad" : "ok"
                        }
                      >
                        {report.errors_by_id[selected][k].join(", ") || "Pass"}
                      </b>
                    </div>
                  ))}
                </div>
                <form
                  onChange={() => setSaved(false)}
                  onSubmit={async (e) => {
                    e.preventDefault();
                    let data = new FormData(e.currentTarget);
                    lock(true);
                    try {
                      const next = await api<Run>(
                        "runs/" + run.id + "/reviews",
                        { ...Object.fromEntries(data), task: selected },
                      );
                      setRun(next);
                      setSaved(true);
                      fail("");
                    } catch (e) {
                      fail(String(e));
                    } finally {
                      lock(false);
                    }
                  }}
                >
                  <label>
                    Review decision
                    <select
                      name="decision"
                      defaultValue={
                        Object.hasOwn(run.reviews, selected)
                          ? run.reviews[selected].decision
                          : "investigate"
                      }
                    >
                      <option>investigate</option>
                      <option>blocked</option>
                      <option>accepted</option>
                    </select>
                  </label>
                  <textarea
                    aria-label="Reason"
                    name="reason"
                    placeholder="Explain your decision"
                    required
                    maxLength={800}
                    defaultValue={
                      Object.hasOwn(run.reviews, selected)
                        ? run.reviews[selected].reason
                        : ""
                    }
                  />
                  <div className="row">
                    <button className="primary" disabled={busy}>
                      Save review
                    </button>
                    <span role="status">{saved ? "Saved" : ""}</span>
                  </div>
                </form>
              </aside>
            )}
          </div>
        </>
      ) : (
        <button disabled={busy} onClick={() => load()}>
          {busy ? "Loading…" : "Retry"}
        </button>
      )}
    </Shell>
  );
}
start(App);
