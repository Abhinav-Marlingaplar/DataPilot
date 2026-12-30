import { useEffect } from "react";
import { api } from "./api";
import { useLoad } from "./useLoad";

export const isActive = (status: string) => status === "QUEUED" || status === "PROCESSING";

/** The user's analyses (optionally for one dataset), refreshed every 1.5 s while any of them is still running. */
export function useJobs(datasetId?: string, limit = 50) {
  const state = useLoad(() => api.listJobs(limit, datasetId), [datasetId, limit]);
  const running = state.data?.some((j) => isActive(j.status)) ?? false;
  useEffect(() => {
    if (!running) return;
    const t = setInterval(state.reload, 1500);
    return () => clearInterval(t);
  }, [running, state.reload]);
  return state;
}
