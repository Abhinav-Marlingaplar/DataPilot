import { Link } from "react-router-dom";
import UploadZone from "../components/UploadZone";
import { buttonStyles, Card, CountUp, EmptyState, ErrorBanner, Page, PageLoader, StatCard, StatusBadge } from "../components/ui";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";
import { fmtDate, fmtNumber } from "../lib/format";
import { useLoad } from "../lib/useLoad";

const ICON = {
  datasets: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6m-16 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  rows: "M4 5h16v14H4zM4 10h16M4 15h16",
  done: "M5 12l4 4L19 7",
};

export default function Dashboard() {
  const { user } = useAuth();
  const datasets = useLoad(() => api.listDatasets());
  const jobs = useLoad(() => api.listJobs(200));

  if (datasets.loading || jobs.loading) return <PageLoader />;
  const ds = datasets.data ?? [];
  const js = jobs.data ?? [];

  return (
    <Page>
      <div data-enter className="relative mb-8 overflow-hidden rounded-3xl bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-600 px-7 py-8 text-white shadow-[0_30px_80px_-35px_rgba(79,70,229,0.75)] ring-1 ring-white/10 sm:px-9">
        <div className="pointer-events-none absolute inset-0 opacity-25 [background-image:linear-gradient(to_right,rgb(255_255_255/0.25)_1px,transparent_1px),linear-gradient(to_bottom,rgb(255_255_255/0.25)_1px,transparent_1px)] [background-size:40px_40px] [mask-image:radial-gradient(ellipse_at_top_right,#000_20%,transparent_70%)]" />
        <div className="pointer-events-none absolute -right-16 -top-20 size-72 rounded-full bg-sky-300/25 blur-3xl" />
        <div className="relative flex flex-wrap items-end justify-between gap-6">
          <div>
            <p className="text-sm font-medium text-indigo-100">Welcome back{user ? `, ${user.email.split("@")[0]}` : ""}</p>
            <h1 className="mt-1 text-balance text-3xl font-semibold tracking-tight">What would you like to learn from your data?</h1>
            <p className="mt-2 max-w-lg text-indigo-100/90">Upload a CSV and DataPilot profiles every column instantly: types, gaps and statistics.</p>
          </div>
          <Link to="/app/datasets" className={`${buttonStyles("secondary")} !bg-white !text-indigo-700 !ring-0 hover:!bg-indigo-50`}>
            Upload a dataset
          </Link>
        </div>
      </div>
      <ErrorBanner message={datasets.error ?? jobs.error} />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Datasets" icon={ICON.datasets} value={<CountUp value={ds.length} />} />
        <StatCard label="Total rows" icon={ICON.rows} value={<CountUp value={ds.reduce((n, d) => n + d.row_count, 0)} />} hint="across all datasets" />
        <StatCard label="Analyses completed" icon={ICON.done} value={<CountUp value={js.filter((j) => j.status === "COMPLETED").length} />} />
      </div>

      {ds.length === 0 ? (
        <div data-enter className="mt-8">
          <Card className="p-7">
            <h2 className="text-lg font-semibold">Upload your first dataset</h2>
            <p className="mb-5 mt-1 text-sm text-slate-500">DataPilot detects every column's type automatically and shows you a profile.</p>
            <UploadZone />
          </Card>
        </div>
      ) : (
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          <div data-enter>
            <Card className="h-full">
              <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
                <h2 className="text-base font-semibold">Recent datasets</h2>
                <Link to="/app/datasets" className="text-sm font-medium text-indigo-600 transition-colors hover:text-indigo-500">View all</Link>
              </div>
              <ul className="divide-y divide-slate-100">
                {ds.slice(0, 5).map((d) => (
                  <li key={d.id}>
                    <Link to={`/app/datasets/${d.id}`} className="group flex items-center justify-between px-6 py-3.5 transition-colors hover:bg-slate-50">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-900 transition-colors group-hover:text-indigo-600">{d.name}</p>
                        <p className="text-xs text-slate-500">{fmtNumber(d.row_count, 0)} rows · {d.col_count} columns</p>
                      </div>
                      <span className="ml-3 shrink-0 text-xs text-slate-400">{fmtDate(d.created_at)}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
          <div data-enter>
            <Card className="h-full">
              <div className="border-b border-slate-100 px-6 py-4"><h2 className="text-base font-semibold">Recent analyses</h2></div>
              {js.length === 0 ? (
                <EmptyState title="No analyses yet" text="Questions you ask about your data will appear here." />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {js.slice(0, 5).map((j) => (
                    <li key={j.id} className="flex items-center justify-between gap-3 px-6 py-3.5">
                      <p className="truncate text-sm text-slate-700">{j.question}</p>
                      <StatusBadge status={j.status} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </Page>
  );
}
