import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AskBar from "../components/AskBar";
import ResultCard from "../components/ResultCard";
import UploadZone from "../components/UploadZone";
import { Card, cx, ErrorBanner, Page, PageLoader } from "../components/ui";
import { api } from "../lib/api";
import { fmtNumber, greeting, timeAgo } from "../lib/format";
import type { Dataset, Job } from "../lib/types";
import { useJobs } from "../lib/useJobs";
import { useLoad } from "../lib/useLoad";

const DOT: Record<string, string> = { COMPLETED: "bg-emerald-400", FAILED: "bg-rose-400", PROCESSING: "bg-sky-400", QUEUED: "bg-slate-300" };

function Check({ done }: { done: boolean }) {
  return (
    <span className={cx("flex size-6 shrink-0 items-center justify-center rounded-full text-white transition-colors duration-500", done ? "bg-gradient-to-br from-indigo-500 to-violet-500 shadow-soft" : "bg-slate-100 ring-1 ring-inset ring-slate-200")}>
      {done && <svg className="size-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12l4 4L19 7" /></svg>}
    </span>
  );
}

/** First run only: where you are and what comes next. Disappears once you have a result. */
function Checklist({ uploaded, analyzed }: { uploaded: boolean; analyzed: boolean }) {
  const steps = [
    { label: "Upload a dataset", done: uploaded },
    { label: "Run an analysis", hint: "Auto-insights or your own question", done: analyzed },
    { label: "See your first result", done: false },
  ];
  return (
    <Card className="animate-page p-5">
      <h2 className="text-sm font-semibold text-slate-900">Getting started</h2>
      <ol className="mt-4 space-y-3.5">
        {steps.map((s) => (
          <li key={s.label} className="flex items-start gap-3">
            <Check done={s.done} />
            <div className="-mt-0.5">
              <p className={cx("text-sm font-medium", s.done ? "text-slate-400 line-through decoration-slate-300" : "text-slate-800")}>{s.label}</p>
              {s.hint && !s.done && <p className="text-xs text-slate-400">{s.hint}</p>}
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}

/** Data-quality warnings, only when there is something worth saying. */
function NeedsAttention({ datasets }: { datasets: Dataset[] }) {
  const items = datasets.flatMap((d) => {
    const out: { id: string; text: string; weight: number }[] = [];
    const missing = (d.missing_cells / Math.max(1, d.row_count * d.col_count)) * 100;
    if (missing >= 5) out.push({ id: d.id, text: `${d.name}: ${fmtNumber(missing, 0)}% of cells are empty`, weight: missing });
    if (d.duplicate_rows > 0 && d.duplicate_rows / Math.max(1, d.row_count) >= 0.01)
      out.push({ id: d.id, text: `${d.name}: ${fmtNumber(d.duplicate_rows, 0)} duplicate rows`, weight: 5 });
    return out;
  }).sort((a, b) => b.weight - a.weight).slice(0, 3);
  if (items.length === 0) return null;

  return (
    <Card className="animate-page overflow-hidden">
      <div className="flex items-center gap-2 border-b border-amber-100 bg-amber-50/60 px-5 py-3">
        <svg className="size-4 text-amber-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 9v4m0 4h.01M10.3 3.9L2.4 18a2 2 0 001.7 3h15.8a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" /></svg>
        <h2 className="text-sm font-semibold text-slate-900">Needs attention</h2>
      </div>
      <ul className="divide-y divide-slate-100">
        {items.map((i) => (
          <li key={i.text}>
            <Link to={`/app/datasets/${i.id}?tab=profile`} className="group flex items-center justify-between gap-3 px-5 py-3 text-sm text-slate-600 transition-colors hover:bg-slate-50">
              <span className="min-w-0 truncate">{i.text}</span>
              <span className="shrink-0 text-slate-300 transition-transform group-hover:translate-x-0.5 group-hover:text-indigo-500">→</span>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function RecentActivity({ jobs, onChanged }: { jobs: Job[]; onChanged: () => void }) {
  return (
    <Card className="animate-page">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
        <h2 className="text-sm font-semibold text-slate-900">Recent activity</h2>
        <Link to="/app/jobs" className="text-sm font-medium text-indigo-600 transition-colors hover:text-indigo-500">View all</Link>
      </div>
      <ul className="divide-y divide-slate-100">
        {jobs.slice(0, 6).map((j) => (
          <li key={j.id} className="flex items-center gap-3 px-5 py-3 transition-colors hover:bg-slate-50">
            <span className={cx("size-2 shrink-0 rounded-full", DOT[j.status], j.status === "PROCESSING" && "animate-pulse")} />
            <Link to={`/app/jobs/${j.id}`} className="min-w-0 flex-1">
              <p className="truncate text-sm text-slate-800">{j.question}</p>
              <p className="truncate text-xs text-slate-400">{j.dataset_name} · {timeAgo(j.created_at)}</p>
            </Link>
            {j.status === "FAILED" && j.error_code !== "unsupported" && (
              <button onClick={() => api.retryJob(j.id).then(onChanged)} className="shrink-0 rounded-lg px-2 py-1 text-xs font-medium text-indigo-600 transition-colors hover:bg-indigo-50">Retry</button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function AskLauncher({ datasets, defaultId }: { datasets: Dataset[]; defaultId: string }) {
  const navigate = useNavigate();
  const [id, setId] = useState(defaultId);
  return (
    <Card className="p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold tracking-tight text-slate-900">Ask about your data</h2>
        <label className="flex items-center gap-2 text-sm text-slate-500">
          Dataset
          <select value={id} onChange={(e) => setId(e.target.value)}
            className="max-w-[14rem] truncate rounded-lg border-0 bg-white py-1.5 pl-3 pr-8 text-sm font-medium text-slate-800 shadow-soft ring-1 ring-inset ring-slate-200 transition-shadow hover:ring-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500">
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
      </div>
      <AskBar key={id} datasetId={id} onStarted={() => navigate(`/app/datasets/${id}`)} />
    </Card>
  );
}

export default function Dashboard() {
  const datasets = useLoad(() => api.listDatasets());
  const jobs = useJobs(undefined, 200);
  if (datasets.loading || jobs.loading) return <PageLoader />;

  const ds = datasets.data ?? [];
  const js = jobs.data ?? [];
  const latest = js.find((j) => j.status === "COMPLETED");
  const summary = ds.length === 0
    ? "Upload a dataset to get started."
    : [`${ds.length} dataset${ds.length === 1 ? "" : "s"}`, `${js.length} analys${js.length === 1 ? "is" : "es"}`, js[0] && `last run ${timeAgo(js[0].created_at)}`].filter(Boolean).join(" · ");

  return (
    <Page>
      <div data-enter className="mb-8">
        <h1 className="bg-gradient-to-br from-slate-900 to-slate-600 bg-clip-text pb-0.5 text-3xl font-semibold tracking-tight text-transparent">{greeting()}</h1>
        <p className="mt-1.5 text-[15px] text-slate-500">{summary}</p>
      </div>
      <ErrorBanner message={datasets.error ?? jobs.error} />

      {ds.length === 0 ? (
        <div data-enter className="mx-auto max-w-2xl">
          <Card className="p-8">
            <h2 className="text-xl font-semibold tracking-tight text-slate-900">Let's analyze your first dataset</h2>
            <p className="mb-6 mt-1.5 text-[15px] text-slate-500">Upload a spreadsheet and DataPilot profiles every column. Then ask questions or generate auto-insights with charts.</p>
            <UploadZone />
          </Card>
        </div>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
          <div data-enter className="space-y-6">
            <AskLauncher datasets={ds} defaultId={js[0]?.dataset_id ?? ds[0].id} />
            {latest && (
              <section className="animate-page">
                <h2 className="mb-3 text-sm font-semibold text-slate-500">Continue where you left off</h2>
                <ResultCard job={latest} compact />
              </section>
            )}
          </div>
          <aside data-enter className="space-y-6">
            {!latest && <Checklist uploaded analyzed={js.length > 0} />}
            <NeedsAttention datasets={ds} />
            {js.length > 0 && <RecentActivity jobs={js} onChanged={jobs.reload} />}
          </aside>
        </div>
      )}
    </Page>
  );
}
