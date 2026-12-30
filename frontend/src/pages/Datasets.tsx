import { Link } from "react-router-dom";
import UploadZone from "../components/UploadZone";
import { Button, Card, EmptyState, ErrorBanner, Page, PageHeader, PageLoader } from "../components/ui";
import { api } from "../lib/api";
import { fmtBytes, fmtDate, fmtNumber } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useState } from "react";

export default function Datasets() {
  const { data, error, loading, reload } = useLoad(() => api.listDatasets());
  const [deleteError, setDeleteError] = useState<string | null>(null);

  async function remove(id: string, name: string) {
    if (!window.confirm(`Delete "${name}"? Its analyses will be deleted too.`)) return;
    setDeleteError(null);
    try {
      await api.deleteDataset(id);
      await reload();
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : "Could not delete the dataset.");
    }
  }

  if (loading) return <PageLoader />;
  const datasets = data ?? [];

  return (
    <Page>
      <PageHeader title="Datasets" subtitle="Upload a CSV, Excel or JSON file and DataPilot will profile it automatically." />
      <div className="space-y-6">
        <div data-enter><UploadZone /></div>
        <ErrorBanner message={error ?? deleteError} />
        <div data-enter><Card>
          {datasets.length === 0 ? (
            <EmptyState title="No datasets yet" text="Upload a file above to get started." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3 font-medium">Name</th>
                    <th className="px-5 py-3 font-medium text-right">Rows</th>
                    <th className="px-5 py-3 font-medium text-right">Columns</th>
                    <th className="px-5 py-3 font-medium text-right">Size</th>
                    <th className="px-5 py-3 font-medium">Uploaded</th>
                    <th className="px-5 py-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {datasets.map((d) => (
                    <tr key={d.id} className="transition-colors hover:bg-slate-50">
                      <td className="px-5 py-3">
                        <Link to={`/app/datasets/${d.id}`} className="font-medium text-slate-900 transition-colors hover:text-indigo-600">{d.name}</Link>
                        <p className="text-xs text-slate-400">{d.original_filename}</p>
                      </td>
                      <td className="px-5 py-3 text-right tabular-nums">{fmtNumber(d.row_count, 0)}</td>
                      <td className="px-5 py-3 text-right tabular-nums">{d.col_count}</td>
                      <td className="px-5 py-3 text-right tabular-nums">{fmtBytes(d.size_bytes)}</td>
                      <td className="px-5 py-3 text-slate-500">{fmtDate(d.created_at)}</td>
                      <td className="px-5 py-3 text-right">
                        <Button variant="danger" className="px-2.5 py-1 text-xs" onClick={() => remove(d.id, d.name)}>Delete</Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card></div>
      </div>
    </Page>
  );
}
