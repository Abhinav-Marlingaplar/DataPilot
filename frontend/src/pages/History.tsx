import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button, Card, cx, EmptyState, ErrorBanner, Page, PageHeader, PageLoader, StatusBadge } from "../components/ui";
import { api } from "../lib/api";
import { fmtNumber, timeAgo } from "../lib/format";
import { useJobs } from "../lib/useJobs";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "COMPLETED", label: "Completed" },
  { id: "running", label: "Running" },
  { id: "FAILED", label: "Failed" },
] as const;

export default function History() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useJobs(undefined, 200);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]["id"]>("all");

  if (loading) return <PageLoader />;
  const all = data ?? [];
  const rows = all.filter((j) => filter === "all" || (filter === "running" ? j.status === "QUEUED" || j.status === "PROCESSING" : j.status === filter));

  return (
    <Page>
      <PageHeader title="History" subtitle="Every analysis you've run. Open one to see its chart, table and plan." />
      <ErrorBanner message={error} />
      <div data-enter className="mb-5 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button key={f.id} onClick={() => setFilter(f.id)}
            className={cx("rounded-full px-3.5 py-1.5 text-sm font-medium transition-all duration-200",
              filter === f.id ? "bg-indigo-600 text-white shadow-soft" : "bg-white/70 text-slate-600 ring-1 ring-slate-900/5 hover:bg-white")}>
            {f.label}
          </button>
        ))}
      </div>
      <div data-enter>
        <Card>
          {rows.length === 0 ? (
            <EmptyState title={all.length === 0 ? "No analyses yet" : "Nothing here"} text={all.length === 0 ? "Open a dataset and generate auto-insights or ask a question." : "No analyses match this filter."}
              action={all.length === 0 ? <Link to="/app/datasets" className="text-sm font-medium text-indigo-600">Go to datasets →</Link> : undefined} />
          ) : (
            <ul className="divide-y divide-slate-100">
              {rows.map((j) => {
                const seconds = j.started_at && j.finished_at ? (new Date(j.finished_at).getTime() - new Date(j.started_at).getTime()) / 1000 : null;
                return (
                  <li key={j.id} onClick={() => navigate(`/app/jobs/${j.id}`)} className="group flex cursor-pointer items-center gap-4 px-5 py-4 transition-colors hover:bg-slate-50">
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-slate-900 transition-colors group-hover:text-indigo-600">{j.question}</p>
                      <p className="mt-0.5 truncate text-sm text-slate-400">
                        {j.dataset_name} · {j.mode === "insight" ? "Auto-insight" : "Question"} · {timeAgo(j.created_at)}{seconds !== null && ` · ${fmtNumber(seconds, 1)} s`}
                      </p>
                    </div>
                    {j.status === "FAILED" && j.error_code !== "unsupported" && (
                      <Button variant="secondary" className="px-3 py-1.5 text-xs" onClick={(e) => { e.stopPropagation(); api.retryJob(j.id).then(reload); }}>Retry</Button>
                    )}
                    <StatusBadge status={j.status} />
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>
    </Page>
  );
}
