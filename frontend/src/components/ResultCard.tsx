import { lazy, Suspense, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { fmtCell, fmtNumber, timeAgo } from "../lib/format";
import type { Job, JobResult } from "../lib/types";
import { Button, Card, cx, StatusBadge } from "./ui";

// Recharts is a big dependency: load it only when a chart is actually shown.
const ChartView = lazy(() => import("./ChartView"));

const ERRORS: Record<string, string> = {
  unsupported: "This question can't be answered with the analyses DataPilot supports.",
  invalid_plan: "The AI's plan didn't match your columns, even after a second try.",
  execution_failed: "The analysis couldn't be computed on this data.",
  llm_unavailable: "The AI service is temporarily unavailable.",
  llm_error: "The AI service rejected the request.",
  dataset_missing: "The dataset no longer exists.",
  worker_lost: "The analysis was interrupted before it finished.",
  internal_error: "Something went wrong while running this analysis.",
};

const STEPS = ["Queued", "Analyzing", "Done"];

function Progress({ status }: { status: string }) {
  const at = status === "PROCESSING" ? 1 : 0;
  return (
    <div className="py-3">
      <div className="mb-4 h-1.5 overflow-hidden rounded-full bg-slate-100">
        <div className="skeleton animate-shimmer h-full w-2/3 rounded-full !bg-[linear-gradient(90deg,#c7d2fe,#818cf8,#c7d2fe)]" />
      </div>
      <ol className="flex items-center gap-2 text-sm">
        {STEPS.map((s, i) => (
          <li key={s} className="flex items-center gap-2">
            <span className={cx("relative flex size-2.5 rounded-full", i <= at ? "bg-indigo-500" : "bg-slate-200")}>
              {i === at && <span className="ping-soft absolute inset-0 rounded-full bg-indigo-400" />}
            </span>
            <span className={i === at ? "font-medium text-slate-800" : "text-slate-400"}>{s}</span>
            {i < STEPS.length - 1 && <span className="mx-1 h-px w-6 bg-slate-200" />}
          </li>
        ))}
      </ol>
    </div>
  );
}

function ResultTable({ table }: { table: JobResult["table"] }) {
  const shown = table.rows.slice(0, 100);
  return (
    <div>
      <div className="max-h-72 overflow-auto rounded-xl ring-1 ring-slate-900/5">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>{table.columns.map((c) => <th key={c} className="whitespace-nowrap px-4 py-2.5 font-medium">{c}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {shown.map((r, i) => (
              <tr key={i} className="transition-colors hover:bg-slate-50">
                {r.map((v, j) => (
                  <td key={j} className={cx("max-w-[18rem] truncate whitespace-nowrap px-4 py-2 tabular-nums", v === null && "text-slate-300")} title={v === null ? undefined : String(v)}>
                    {fmtCell(v)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {(table.truncated || table.rows.length > shown.length) && (
        <p className="mt-2 text-xs text-slate-400">Showing the first {shown.length.toLocaleString()} of {table.total_rows.toLocaleString()} rows.</p>
      )}
    </div>
  );
}

function Toggle({ open, onClick, children }: { open: boolean; onClick: () => void; children: string }) {
  return (
    <button onClick={onClick} className="group inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-indigo-600">
      <svg className={cx("size-4 transition-transform duration-200", open && "rotate-90")} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 6l6 6-6 6" /></svg>
      {children}
    </button>
  );
}

/** One analysis: its question, live progress, then the explanation, chart, table and the plan that was run. */
export default function ResultCard({ job, compact = false, onChanged }: { job: Job; compact?: boolean; onChanged?: () => void }) {
  const [result, setResult] = useState<JobResult | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [showTable, setShowTable] = useState(false);
  const [showPlan, setShowPlan] = useState(false);
  const [retrying, setRetrying] = useState(false);

  useEffect(() => {
    if (job.status !== "COMPLETED" || result) return;
    api.getResult(job.id).then(setResult).catch((e) => setLoadError(e instanceof Error ? e.message : "Could not load the result."));
  }, [job.id, job.status, result]);

  async function retry() {
    setRetrying(true);
    try {
      await api.retryJob(job.id);
      onChanged?.();
    } finally {
      setRetrying(false);
    }
  }

  const insight = job.mode === "insight";
  const seconds = job.started_at && job.finished_at ? (new Date(job.finished_at).getTime() - new Date(job.started_at).getTime()) / 1000 : null;

  return (
    <Card className="animate-page p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <span className={cx("mb-2 inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
            insight ? "bg-violet-50 text-violet-700 ring-violet-600/15" : "bg-indigo-50 text-indigo-700 ring-indigo-600/15")}>
            <svg className="size-3" viewBox="0 0 24 24" fill="currentColor"><path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3z" /></svg>
            {insight ? "Auto-insight" : "Question"}
          </span>
          <h3 className="text-lg font-semibold tracking-tight text-slate-900">{job.question}</h3>
          <p className="mt-0.5 text-sm text-slate-400">
            {job.dataset_name && <>{job.dataset_name} · </>}{timeAgo(job.created_at)}{seconds !== null && <> · {fmtNumber(seconds, 1)} s</>}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={job.status} />
          {compact && job.status === "COMPLETED" && (
            <Link to={`/app/jobs/${job.id}`} className="rounded-lg px-2.5 py-1 text-sm font-medium text-indigo-600 transition-colors hover:bg-indigo-50">Open →</Link>
          )}
        </div>
      </div>

      {(job.status === "QUEUED" || job.status === "PROCESSING") && <Progress status={job.status} />}

      {job.status === "FAILED" && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50/70 px-4 py-3">
          <div className="min-w-0 text-sm">
            <p className="font-medium text-rose-800">{ERRORS[job.error_code ?? ""] ?? "This analysis failed."}</p>
            {job.last_error && <p className="mt-0.5 break-words text-rose-600/90">{job.last_error}</p>}
          </div>
          {job.error_code !== "unsupported" && <Button variant="secondary" loading={retrying} onClick={retry} className="shrink-0">Retry</Button>}
        </div>
      )}

      {loadError && <p className="mt-4 text-sm text-rose-600">{loadError}</p>}

      {job.status === "COMPLETED" && !result && !loadError && <div className="skeleton animate-shimmer mt-4 h-56 rounded-xl" />}

      {result && (
        <div className="mt-4 space-y-5">
          <p className="text-[15px] leading-relaxed text-slate-600">{result.explanation}</p>

          {result.chart && (
            <Suspense fallback={<div className="skeleton animate-shimmer h-60 rounded-xl" />}>
              <div className="rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-900/[0.04]">
                <p className="mb-1 px-1 text-sm font-medium text-slate-700">{result.chart.title}</p>
                <ChartView spec={result.chart} height={compact ? 224 : 288} />
                {result.chart.truncated && <p className="px-1 pt-1 text-xs text-slate-400">The chart shows the first entries; the table has everything.</p>}
              </div>
            </Suspense>
          )}

          {!compact && (
            <>
              {result.chart ? (
                <div>
                  <Toggle open={showTable} onClick={() => setShowTable((v) => !v)}>{`Table (${result.table.total_rows.toLocaleString()} rows)`}</Toggle>
                  {showTable && <div className="animate-page mt-3"><ResultTable table={result.table} /></div>}
                </div>
              ) : (
                <ResultTable table={result.table} />
              )}

              <div>
                <Toggle open={showPlan} onClick={() => setShowPlan((v) => !v)}>How this was computed</Toggle>
                {showPlan && (
                  <div className="animate-page mt-3 space-y-3">
                    <div className="flex flex-wrap gap-2 text-xs text-slate-500">
                      <span className="rounded-full bg-slate-100 px-2.5 py-1">{result.model === "auto-insight" ? "Chosen from your columns" : `Planned by ${result.model}`}</span>
                      <span className="rounded-full bg-slate-100 px-2.5 py-1">Calculated with Pandas</span>
                      {result.stats.rows_total != null && <span className="rounded-full bg-slate-100 px-2.5 py-1">{fmtNumber(result.stats.rows_after_filters, 0)} of {fmtNumber(result.stats.rows_total, 0)} rows used</span>}
                      {result.duration_ms != null && <span className="rounded-full bg-slate-100 px-2.5 py-1">{result.duration_ms} ms</span>}
                    </div>
                    <pre className="max-h-64 overflow-auto rounded-xl bg-slate-50 p-4 font-mono text-[12.5px] leading-6 text-slate-600 ring-1 ring-slate-900/5">{JSON.stringify(result.plan, null, 2)}</pre>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}
    </Card>
  );
}
