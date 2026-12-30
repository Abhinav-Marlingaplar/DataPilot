import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import ResultCard from "../components/ResultCard";
import { ErrorBanner, PageLoader } from "../components/ui";
import { api } from "../lib/api";
import { isActive } from "../lib/useJobs";
import { useLoad } from "../lib/useLoad";

/** One analysis on its own page: a shareable link to its full result. */
export default function JobDetail() {
  const { id = "" } = useParams();
  const { data: job, error, loading, reload } = useLoad(() => api.getJob(id), [id]);
  const running = job ? isActive(job.status) : false;

  useEffect(() => {
    if (!running) return;
    const t = setInterval(reload, 1500);
    return () => clearInterval(t);
  }, [running, reload]);

  if (loading) return <PageLoader />;
  if (error || !job) return (
    <>
      <ErrorBanner message={error ?? "Analysis not found."} />
      <Link to="/app/jobs" className="mt-4 inline-block text-sm font-medium text-indigo-600">← Back to history</Link>
    </>
  );
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <Link to="/app/jobs" className="text-slate-500 transition-colors hover:text-indigo-600">← History</Link>
        <Link to={`/app/datasets/${job.dataset_id}`} className="font-medium text-indigo-600 transition-colors hover:text-indigo-500">Open dataset →</Link>
      </div>
      <ResultCard job={job} onChanged={reload} />
    </div>
  );
}
