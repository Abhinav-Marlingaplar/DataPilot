import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import AskBar from "../components/AskBar";
import ResultCard from "../components/ResultCard";
import { Button, Card, EmptyState, ErrorBanner, Page, PageHeader, PageLoader, TypeBadge } from "../components/ui";
import { api } from "../lib/api";
import { fmtBytes, fmtNumber, summarize } from "../lib/format";
import { useJobs } from "../lib/useJobs";
import { useLoad } from "../lib/useLoad";
import type { DatasetDetail as Detail } from "../lib/types";

const PAGE = 50;

function ProfileTable({ ds }: { ds: Detail }) {
  return (
    <Card className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-5 py-3 font-medium">Column</th>
            <th className="px-5 py-3 font-medium">Type</th>
            <th className="px-5 py-3 font-medium">Missing</th>
            <th className="px-5 py-3 font-medium text-right">Unique</th>
            <th className="px-5 py-3 font-medium">Summary</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {ds.columns.map((c) => {
            const pct = ds.row_count ? (c.null_count / ds.row_count) * 100 : 0;
            return (
              <tr key={c.position} className="transition-colors hover:bg-slate-50">
                <td className="px-5 py-3 font-medium text-slate-900">{c.name}</td>
                <td className="px-5 py-3"><TypeBadge type={c.inferred_type} /></td>
                <td className="px-5 py-3">
                  {c.null_count === 0 ? (
                    <span className="text-slate-400">none</span>
                  ) : (
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100">
                        <div className="h-full rounded-full bg-amber-500" style={{ width: `${Math.max(pct, 3)}%` }} />
                      </div>
                      <span className="text-xs tabular-nums text-slate-600">{fmtNumber(c.null_count, 0)} ({fmtNumber(pct, 1)}%)</span>
                    </div>
                  )}
                </td>
                <td className="px-5 py-3 text-right tabular-nums">{fmtNumber(c.unique_count, 0)}</td>
                <td className="px-5 py-3 text-slate-600">{summarize(c)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Card>
  );
}

function PreviewTable({ id }: { id: string }) {
  const [offset, setOffset] = useState(0);
  const { data, error, loading } = useLoad(() => api.preview(id, PAGE, offset), [id, offset]);

  if (error) return <ErrorBanner message={error} />;
  if (!data) return loading ? <PageLoader /> : null;
  const end = Math.min(offset + PAGE, data.total_rows);

  return (
    <Card className="overflow-hidden">
      <div className="max-h-[32rem] overflow-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-2.5 font-medium text-slate-400">#</th>
              {data.columns.map((c) => <th key={c} className="whitespace-nowrap px-4 py-2.5 font-medium">{c}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.rows.map((row, i) => (
              <tr key={offset + i} className="transition-colors hover:bg-slate-50">
                <td className="px-4 py-2 text-xs tabular-nums text-slate-400">{offset + i + 1}</td>
                {row.map((v, j) => (
                  <td key={j} className="max-w-[16rem] truncate whitespace-nowrap px-4 py-2" title={v ?? undefined}>
                    {v ?? <span className="text-slate-300">null</span>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-sm text-slate-500">
        <span>Rows {fmtNumber(offset + 1, 0)}–{fmtNumber(end, 0)} of {fmtNumber(data.total_rows, 0)}</span>
        <div className="flex gap-2">
          <Button variant="secondary" className="px-3 py-1.5" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button>
          <Button variant="secondary" className="px-3 py-1.5" disabled={end >= data.total_rows} onClick={() => setOffset(offset + PAGE)}>Next</Button>
        </div>
      </div>
    </Card>
  );
}

type Tab = "analyze" | "profile" | "preview";

/** Ask a question or generate auto-insights, then see every analysis of this dataset stacked below. */
function AnalyzePanel({ ds }: { ds: Detail }) {
  const jobs = useJobs(ds.id);
  const list = jobs.data ?? [];
  return (
    <div className="space-y-5">
      <Card className="p-5"><AskBar datasetId={ds.id} onStarted={jobs.reload} /></Card>
      {jobs.error && <ErrorBanner message={jobs.error} />}
      {jobs.loading ? (
        <div className="skeleton animate-shimmer h-48 rounded-2xl" />
      ) : list.length === 0 ? (
        <Card>
          <EmptyState title="No analyses yet" text="Generate auto-insights for an instant overview, or ask your own question about this data." />
        </Card>
      ) : (
        list.map((j) => <ResultCard key={j.id} job={j} onChanged={jobs.reload} />)
      )}
    </div>
  );
}

const SOURCE: Record<string, string> = { xlsx: "Excel", json: "JSON", jsonl: "JSON Lines" };

export default function DatasetDetail() {
  const { id = "" } = useParams();
  const { data: ds, error, loading } = useLoad(() => api.getDataset(id), [id]);
  const [params, setParams] = useSearchParams();
  const tab = (["analyze", "profile", "preview"].includes(params.get("tab") ?? "") ? params.get("tab") : "analyze") as Tab;

  if (loading) return <PageLoader />;
  if (error || !ds) {
    return (
      <>
        <ErrorBanner message={error ?? "Dataset not found."} />
        <Link to="/app/datasets" className="mt-4 inline-block text-sm font-medium text-indigo-600">← Back to datasets</Link>
      </>
    );
  }

  const src = ds.profile.source_format ? SOURCE[ds.profile.source_format] : undefined;
  const subtitle = [ds.original_filename, src && `Imported from ${src}${ds.profile.sheet ? ` (sheet "${ds.profile.sheet}")` : ""}`].filter(Boolean).join(" · ");
  const facts = [
    `${fmtNumber(ds.row_count, 0)} rows`, `${ds.col_count} columns`, fmtBytes(ds.size_bytes),
    `${fmtNumber(ds.profile.missing_cells, 0)} missing cells`, `${fmtNumber(ds.profile.duplicate_rows, 0)} duplicate rows`,
  ];
  const tabClass = (t: Tab) =>
    `border-b-2 px-1 pb-3 text-sm font-medium transition-colors ${tab === t ? "border-indigo-600 text-indigo-700" : "border-transparent text-slate-500 hover:text-slate-700"}`;

  return (
    <Page>
      <Link to="/app/datasets" className="mb-4 inline-block text-sm text-slate-500 transition-colors hover:text-indigo-600">← Datasets</Link>
      <PageHeader title={ds.name} subtitle={subtitle} />

      <div data-enter className="mb-7 flex flex-wrap gap-2">
        {facts.map((f) => (
          <span key={f} className="rounded-full border border-white/70 bg-white/70 px-3.5 py-1.5 text-sm text-slate-600 shadow-soft ring-1 ring-slate-900/5 backdrop-blur">{f}</span>
        ))}
      </div>

      <div data-enter className="mb-5 flex gap-6 border-b border-slate-200">
        {(["analyze", "profile", "preview"] as Tab[]).map((t) => (
          <button key={t} className={tabClass(t)} onClick={() => setParams({ tab: t }, { replace: true })}>{t[0].toUpperCase() + t.slice(1)}</button>
        ))}
      </div>
      <div key={tab} className="animate-page">
        {tab === "analyze" ? <AnalyzePanel ds={ds} /> : tab === "profile" ? <ProfileTable ds={ds} /> : <PreviewTable id={ds.id} />}
      </div>
    </Page>
  );
}
