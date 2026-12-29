import { Link } from "react-router-dom";
import { buttonStyles, cx } from "../components/ui";
import { LANDING_ONLY, REPO_URL } from "../lib/config";

const ICONS = {
  upload: "M12 16V4m0 0L8 8m4-4l4 4M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3",
  sparkle: "M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3zM19 15l.7 1.8L21.5 17.5l-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7L19 15z",
  chart: "M4 19V5m0 14h16M8 15v-4m4 4V8m4 7v-2",
  shield: "M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3zM9 12l2 2 4-4",
  database: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6m-16 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  table: "M4 5h16v14H4zM4 10h16M10 5v14",
  lock: "M7 11V8a5 5 0 0110 0v3M6 11h12v9H6z",
  check: "M5 12l4 4L19 7",
  arrow: "M5 12h14m-6-6l6 6-6 6",
  copy: "M8 8h11v12H8zM5 16V4h11",
} as const;

export type IconName = keyof typeof ICONS;

export function Icon({ name, className = "size-5" }: { name: IconName; className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={ICONS[name]} />
    </svg>
  );
}

export function SectionHeading({ eyebrow, title, text }: { eyebrow: string; title: string; text?: string }) {
  return (
    <div className="mx-auto max-w-2xl text-center">
      <p data-reveal className="inline-flex items-center gap-2 rounded-full border border-indigo-200/60 bg-white/60 px-3.5 py-1 text-xs font-semibold uppercase tracking-widest text-indigo-600 shadow-soft backdrop-blur"><span className="size-1.5 rounded-full bg-indigo-500" />{eyebrow}</p>
      <h2 data-reveal className="mt-4 text-balance bg-gradient-to-br from-slate-900 via-slate-800 to-slate-500 bg-clip-text pb-1 text-3xl font-semibold tracking-tight text-transparent sm:text-[2.6rem] sm:leading-tight">{title}</h2>
      {text && <p data-reveal className="mt-4 text-balance text-lg leading-relaxed text-slate-500">{text}</p>}
    </div>
  );
}

export function GitHubMark({ className = "size-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <path d="M12 .5C5.65.5.5 5.65.5 12a11.5 11.5 0 007.86 10.92c.58.1.79-.25.79-.56v-2c-3.2.7-3.87-1.37-3.87-1.37-.53-1.33-1.28-1.69-1.28-1.69-1.05-.71.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 015.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.84 1.19 3.1 0 4.42-2.7 5.39-5.26 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0023.5 12C23.5 5.65 18.35.5 12 .5z" />
    </svg>
  );
}

/**
 * Main buttons. Local app: try it / log in (or open it when signed in).
 * Public showcase (Vercel): watch the demo / view the source.
 */
export function Ctas({ signedIn, size = "lg" }: { signedIn: boolean; size?: "lg" | "sm" }) {
  const pad = size === "lg" ? "px-5 py-3 text-[15px]" : "";
  const primary = cx(buttonStyles("primary"), pad);
  const secondary = cx(buttonStyles("secondary"), pad);
  const arrow = <Icon name="arrow" className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" />;

  if (LANDING_ONLY) {
    return (
      <>
        <a href="#demo" className={primary}>Watch the demo {arrow}</a>
        <a href={REPO_URL} target="_blank" rel="noreferrer" className={secondary}><GitHubMark className="size-4" />View source</a>
      </>
    );
  }
  if (signedIn) {
    return <Link to="/app" className={primary}>Open the app {arrow}</Link>;
  }
  return (
    <>
      <Link to="/register" className={primary}>Try the app {arrow}</Link>
      <Link to="/login" className={secondary}>Log in</Link>
    </>
  );
}
