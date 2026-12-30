import type { Dataset, DatasetDetail, Job, JobResult, Meta, Preview, User } from "./types";

const TOKEN_KEY = "datapilot_token";
export const UNAUTHORIZED_EVENT = "datapilot:unauthorized";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  let res: Response;
  try {
    res = await fetch(`/api/v1${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "network", "Can't reach the server. Is it running?");
  }
  if (res.status === 204) return undefined as T;

  const body = await res.json().catch(() => null);
  if (!res.ok) {
    // An expired/invalid token anywhere sends the user back to the login screen (login itself is excluded).
    if (res.status === 401 && token) {
      tokenStore.clear();
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    const err = body?.error;
    throw new ApiError(res.status, err?.code ?? "error", err?.message ?? `Request failed (${res.status})`);
  }
  return body as T;
}

interface TokenResponse {
  access_token: string;
  user: User;
}

const json = (data: unknown) => ({ method: "POST", body: JSON.stringify(data) });

export const api = {
  login: (email: string, password: string) => request<TokenResponse>("/auth/login", json({ email, password })),
  register: (email: string, password: string) => request<TokenResponse>("/auth/register", json({ email, password })),
  me: () => request<User>("/auth/me"),

  listDatasets: () => request<Dataset[]>("/datasets"),
  getDataset: (id: string) => request<DatasetDetail>(`/datasets/${id}`),
  deleteDataset: (id: string) => request<void>(`/datasets/${id}`, { method: "DELETE" }),
  preview: (id: string, limit: number, offset: number) =>
    request<Preview>(`/datasets/${id}/preview?limit=${limit}&offset=${offset}`),
  uploadDataset: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DatasetDetail>("/datasets", { method: "POST", body: form });
  },

  meta: () => request<Meta>("/meta"),
  listJobs: (limit = 50, datasetId?: string) =>
    request<Job[]>(`/jobs?limit=${limit}${datasetId ? `&dataset_id=${datasetId}` : ""}`),
  getJob: (id: string) => request<Job>(`/jobs/${id}`),
  getResult: (id: string) => request<JobResult>(`/jobs/${id}/result`),
  retryJob: (id: string) => request<Job>(`/jobs/${id}/retry`, { method: "POST" }),
  askQuestion: (datasetId: string, question: string) => request<Job>("/jobs", json({ dataset_id: datasetId, question })),
  autoInsights: (datasetId: string) => request<Job[]>("/jobs/auto-insights", json({ dataset_id: datasetId })),
};
