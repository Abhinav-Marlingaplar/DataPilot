// Mirrors the backend's JSON responses (see docs/architecture.md section 7).
export type ColumnType = "numeric" | "categorical" | "boolean" | "datetime" | "text";

export interface User {
  id: string;
  email: string;
}

export interface Column {
  name: string;
  position: number;
  inferred_type: ColumnType;
  null_count: number;
  unique_count: number;
  stats: Record<string, any>;
}

export interface Dataset {
  id: string;
  name: string;
  original_filename: string;
  size_bytes: number;
  row_count: number;
  col_count: number;
  missing_cells: number;
  duplicate_rows: number;
  created_at: string;
}

export interface DatasetDetail extends Dataset {
  profile: {
    encoding: string; delimiter: string; duplicate_rows: number; missing_cells: number;
    source_format?: string; sheet?: string;
  };
  columns: Column[];
}

export interface Preview {
  columns: string[];
  rows: (string | null)[][];
  total_rows: number;
  limit: number;
  offset: number;
}

export type JobStatus = "QUEUED" | "PROCESSING" | "COMPLETED" | "FAILED";

export interface Job {
  id: string;
  dataset_id: string;
  dataset_name: string | null;
  question: string;
  status: JobStatus;
  attempts: number;
  max_attempts: number;
  mode: string;
  error_code: string | null;
  last_error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface Meta {
  ai_enabled: boolean;
  accepted_extensions: string[];
  max_upload_mb: number;
}

export type ChartType = "bar" | "line" | "pie" | "histogram" | "scatter" | "heatmap";

/** The backend picks the chart; see docs/architecture.md section 4.6. */
export interface ChartSpec {
  type: ChartType;
  title: string;
  x: string;
  y: string[];
  data: Record<string, any>[];
  x_label: string;
  y_label: string;
  horizontal: boolean;
  truncated: boolean;
  categories?: string[];
}

export interface JobResult {
  job: Job;
  plan: Record<string, any>;
  explanation: string;
  kind: string;
  table: { columns: string[]; rows: (string | number | boolean | null)[][]; total_rows: number; truncated: boolean };
  stats: Record<string, any>;
  chart: ChartSpec | null;
  model: string | null;
  duration_ms: number | null;
}
