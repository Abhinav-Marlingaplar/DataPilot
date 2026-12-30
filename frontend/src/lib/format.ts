import type { Column } from "./types";

export const fmtNumber = (n: number | null | undefined, digits = 2): string =>
  n == null ? "–" : n.toLocaleString(undefined, { maximumFractionDigits: digits });

export const fmtBytes = (b: number): string =>
  b < 1024 ? `${b} B` : b < 1024 * 1024 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1024 / 1024).toFixed(2)} MB`;

export const fmtDate = (iso: string): string =>
  new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });

export const fmtDateTime = (iso: string): string =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

const day = (iso: string | null | undefined) => (iso ? iso.slice(0, 10) : "–");

/** One-line summary of a column's statistics, depending on its type. */
export function summarize(c: Column): string {
  const s = c.stats;
  switch (c.inferred_type) {
    case "numeric":
      return `${fmtNumber(s.min)} → ${fmtNumber(s.max)} · mean ${fmtNumber(s.mean)}`;
    case "datetime":
      return `${day(s.min)} → ${day(s.max)}`;
    case "boolean":
      return `${fmtNumber(s.true_count, 0)} true · ${fmtNumber(s.false_count, 0)} false`;
    case "categorical": {
      const top = s.top_values?.[0];
      return top ? `most common: ${top.value} (${fmtNumber(top.count, 0)})` : "–";
    }
    default:
      return s.avg_length != null ? `avg length ${fmtNumber(s.avg_length, 0)} chars` : "–";
  }
}

/** "just now", "5 min ago", "3 h ago", "2 d ago", otherwise a date. */
export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "–";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 45) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  if (s < 7 * 86400) return `${Math.round(s / 86400)} d ago`;
  return fmtDate(iso);
}

export const greeting = (): string => {
  const h = new Date().getHours();
  return h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
};

/** A table cell: whole numbers get separators, decimals are trimmed, null shows as a dash. */
export function fmtCell(v: string | number | boolean | null): string {
  if (v === null || v === undefined) return "–";
  if (typeof v === "number") return Number.isInteger(v) ? v.toLocaleString() : v.toLocaleString(undefined, { maximumFractionDigits: 4 });
  return String(v);
}
