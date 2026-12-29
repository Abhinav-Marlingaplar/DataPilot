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
