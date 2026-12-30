// True only in the Vercel build (`vite build --mode landing`): just the marketing page, no login, no API.
export const LANDING_ONLY = import.meta.env.VITE_LANDING_ONLY === "true";

export const REPO_URL: string =
  import.meta.env.VITE_REPO_URL ?? "https://github.com/Abhinav-Marlingaplar/DataPilot";

/**
 * Demo video for the landing page. Any of:
 *  - a YouTube or Vimeo link (embedded with privacy-friendly settings), or
 *  - a video file path/URL, e.g. put demo.mp4 in frontend/public and set VITE_DEMO_VIDEO_URL=/demo.mp4.
 * Empty = an elegant "coming soon" placeholder.
 */
export const DEMO_VIDEO_URL: string = import.meta.env.VITE_DEMO_VIDEO_URL ?? "";
export const DEMO_VIDEO_POSTER: string = import.meta.env.VITE_DEMO_VIDEO_POSTER ?? "";

export function videoSource(url: string): { kind: "embed" | "file"; src: string } | null {
  if (!url) return null;
  const yt = url.match(/(?:youtu\.be\/|[?&]v=|\/embed\/|\/shorts\/)([\w-]{11})/);
  if (yt) return { kind: "embed", src: `https://www.youtube-nocookie.com/embed/${yt[1]}?autoplay=1&rel=0&modestbranding=1` };
  const vimeo = url.match(/vimeo\.com\/(?:video\/)?(\d+)/);
  if (vimeo) return { kind: "embed", src: `https://player.vimeo.com/video/${vimeo[1]}?autoplay=1&dnt=1` };
  return { kind: "file", src: url };
}

/** File types the upload accepts (mirrors the backend; the server is the real gatekeeper). */
export const ACCEPTED_FILES = ".csv,.tsv,.xlsx,.json,.jsonl";
export const ACCEPTED_HINT = "CSV, TSV, Excel or JSON";
