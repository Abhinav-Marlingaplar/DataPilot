import { useRef } from "react";
import { useGsap } from "../lib/motion";
import { SectionHeading } from "./parts";

/* ------------------------------------------------------------------ */
/* System architecture diagram (SVG, scales with its container)        */
/* ------------------------------------------------------------------ */

type Node = { id: string; x: number; y: number; w: number; h: number; title: string; lines: string[]; color: string; icon: string };

/** Small line icons (24×24 grid) drawn inside each node's tile. */
const ICONS: Record<string, string> = {
  browser: "M3 5h18v14H3zM3 9h18M6.5 7h.01M9 7h.01",
  web: "M4 4h16v6H4zM4 14h16v6H4zM8 7h.01M8 17h.01",
  api: "M8 9l-4 3 4 3M16 9l4 3-4 3M13.5 6l-3 12",
  volume: "M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z",
  worker: "M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z",
  db: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6m-16 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
  groq: "M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3zM19 15l.7 1.8 1.8.7-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7L19 15z",
};

const NODES: Node[] = [
  { id: "browser", icon: ICONS.browser, x: 20, y: 218, w: 160, h: 112, title: "Browser", lines: ["React · TypeScript", "Tailwind · GSAP"], color: "#6366f1" },
  { id: "web", icon: ICONS.web, x: 255, y: 218, w: 165, h: 112, title: "Frontend", lines: ["nginx: serves the UI", "proxies /api"], color: "#0ea5e9" },
  { id: "api", icon: ICONS.api, x: 490, y: 96, w: 190, h: 112, title: "API", lines: ["FastAPI · JWT auth", "datasets · jobs"], color: "#8b5cf6" },
  { id: "volume", icon: ICONS.volume, x: 497, y: 242, w: 176, h: 68, title: "File volume", lines: ["uploaded CSVs"], color: "#f59e0b" },
  { id: "worker", icon: ICONS.worker, x: 490, y: 344, w: 190, h: 112, title: "Worker", lines: ["plan → validate", "Pandas → chart"], color: "#10b981" },
  { id: "db", icon: ICONS.db, x: 800, y: 186, w: 178, h: 150, title: "PostgreSQL", lines: ["users · datasets", "profiles · results", "job queue"], color: "#3b82f6" },
  { id: "groq", icon: ICONS.groq, x: 485, y: 514, w: 200, h: 68, title: "Groq API", lines: ["plans only, no rows"], color: "#ec4899" },
];

const EDGES: { d: string; label: string; lx: number; ly: number }[] = [
  { d: "M180 274 H255", label: "HTTP", lx: 217, ly: 274 },
  { d: "M420 262 C455 262 455 152 490 152", label: "/api", lx: 455, ly: 207 },
  { d: "M585 208 V242", label: "writes", lx: 622, ly: 225 },
  { d: "M585 310 V344", label: "reads", lx: 620, ly: 327 },
  { d: "M680 140 C740 140 740 226 800 226", label: "SQL", lx: 740, ly: 183 },
  { d: "M680 400 C740 400 740 300 800 300", label: "claim jobs", lx: 740, ly: 350 },
  { d: "M585 456 V514", label: "question + column metadata", lx: 700, ly: 500 },
];

function Diagram() {
  return (
    <svg viewBox="0 0 1000 600" className="h-auto w-full" role="img" aria-label="DataPilot architecture: browser, frontend, API, worker, PostgreSQL, file volume and Groq">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="#a5b4fc" />
        </marker>
        <filter id="node-shadow" x="-20%" y="-20%" width="140%" height="160%">
          <feDropShadow dx="0" dy="6" stdDeviation="8" floodColor="#4f46e5" floodOpacity="0.10" />
        </filter>
      </defs>

      {/* Docker Compose boundary */}
      <g data-arch-node>
        <rect x="232" y="44" width="758" height="440" rx="26" fill="rgb(255 255 255 / 0.35)" stroke="#c7d2fe" strokeWidth="1.5" strokeDasharray="7 7" />
        <text x="256" y="76" className="fill-indigo-500 text-[13px] font-semibold tracking-wide">DOCKER COMPOSE · RUNS ON YOUR MACHINE</text>
      </g>

      {EDGES.map((e, i) => (
        <g key={i}>
          <path id={`edge-${i}`} data-arch-edge d={e.d} pathLength={1} strokeDasharray={1} fill="none" stroke="#a5b4fc" strokeWidth="2" markerEnd="url(#arrow)" />
          <g data-arch-label>
            <rect x={e.lx - (e.label.length * 3.6 + 10)} y={e.ly - 11} width={e.label.length * 7.2 + 20} height={22} rx={11} fill="white" stroke="#e0e7ff" />
            <text x={e.lx} y={e.ly + 4} textAnchor="middle" className="fill-slate-500 text-[11.5px] font-medium">{e.label}</text>
          </g>
          {/* a small packet travelling along the connection */}
          <circle r="4" fill="#6366f1" className="arch-packet">
            <animateMotion dur={`${2.2 + (i % 3) * 0.5}s`} begin={`${i * 0.35}s`} repeatCount="indefinite">
              <mpath href={`#edge-${i}`} />
            </animateMotion>
          </circle>
        </g>
      ))}

      {NODES.map((n) => {
        const compact = n.h < 90; // one-line nodes: subtitle sits under the title, beside the icon
        return (
          <g key={n.id} data-arch-node filter="url(#node-shadow)">
            <rect x={n.x} y={n.y} width={n.w} height={n.h} rx="18" fill="white" stroke="#e5e7eb" />
            <rect x={n.x + 14} y={n.y + 15} width="38" height="38" rx="11" fill={n.color} fillOpacity="0.1" stroke={n.color} strokeOpacity="0.18" />
            <path d={n.icon} transform={`translate(${n.x + 22} ${n.y + 23}) scale(0.92)`} fill="none" stroke={n.color} strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
            <text x={n.x + 64} y={compact ? n.y + 32 : n.y + 39} className="fill-slate-900 text-[15.5px] font-semibold">{n.title}</text>
            {n.lines.map((l, i) => (
              <text key={l} x={compact ? n.x + 64 : n.x + 16} y={compact ? n.y + 51 : n.y + 75 + i * 18} className="fill-slate-500 text-[12.5px]">{l}</text>
            ))}
          </g>
        );
      })}
    </svg>
  );
}

/** Mobile: the same information as a simple stack (the SVG would be too small to read). */
const STACK = [
  ["Browser", "React UI in your browser"],
  ["Frontend (nginx)", "Serves the UI and proxies /api"],
  ["API (FastAPI)", "Auth, datasets, jobs; writes CSVs to the file volume"],
  ["PostgreSQL", "Users, datasets, profiles, results, and the job queue"],
  ["Worker (Python)", "Claims jobs, plans, validates, runs Pandas, picks a chart"],
  ["Groq API (external)", "Turns a question + column metadata into a plan; never sees rows"],
];

/* ------------------------------------------------------------------ */
/* Pipeline: what happens to one question                              */
/* ------------------------------------------------------------------ */

const STEPS: { title: string; text: string; where: string }[] = [
  { title: "Upload", where: "API", text: "The CSV is validated, stored on the volume and profiled: column types, missing values, statistics." },
  { title: "Ask", where: "API", text: "Your question is saved as a QUEUED job in PostgreSQL. The browser polls its status." },
  { title: "Claim", where: "Worker", text: "A worker claims the job atomically (FOR UPDATE SKIP LOCKED) and sends heartbeats while it runs." },
  { title: "Plan", where: "Groq / demo", text: "The LLM turns the question and column metadata into a JSON plan. Without a key, an offline planner does it." },
  { title: "Validate", where: "Worker", text: "Columns, types and values are checked against the real dataset. One automatic repair if the plan is off." },
  { title: "Compute", where: "Pandas", text: "Pandas executes the plan deterministically. No generated code or SQL is ever run." },
  { title: "Explain", where: "Worker", text: "A chart type is picked from the shape of the result, and a plain-language summary is written." },
  { title: "Deliver", where: "App", text: "The result is stored exactly once and shown. Temporary failures retry with backoff; crashed jobs recover." },
];

const TAG: Record<string, string> = {
  API: "bg-violet-50 text-violet-700 ring-violet-600/15",
  Worker: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
  "Groq / demo": "bg-pink-50 text-pink-700 ring-pink-600/15",
  Pandas: "bg-sky-50 text-sky-700 ring-sky-600/15",
  App: "bg-indigo-50 text-indigo-700 ring-indigo-600/15",
};

/** One section: the component diagram, then the step-by-step pipeline. */
export function Architecture() {
  const ref = useRef<HTMLElement>(null);
  useGsap(ref, (g) => {
    g.set("[data-arch-node]", { opacity: 0, y: 12 });
    g.set("[data-arch-label]", { opacity: 0 });
    g.set("[data-arch-edge]", { strokeDashoffset: 1 });
    g.timeline({ scrollTrigger: { trigger: "[data-arch]", start: "top 80%", end: "center 55%", scrub: 0.6 } })
      .to("[data-arch-node]", { opacity: 1, y: 0, stagger: 0.12, ease: "power2.out" })
      .to("[data-arch-edge]", { strokeDashoffset: 0, stagger: 0.1, ease: "none" }, "-=0.4")
      .to("[data-arch-label]", { opacity: 1, stagger: 0.08 }, "-=0.5");

    g.set("[data-step]", { opacity: 0.25, y: 14 });
    g.timeline({ scrollTrigger: { trigger: "[data-steps]", start: "top 78%", end: "bottom 62%", scrub: 0.5 } })
      .to("[data-pipe-bar]", { scaleX: 1, ease: "none", duration: 1 }, 0)
      .to("[data-step]", { opacity: 1, y: 0, stagger: 0.11, duration: 0.25, ease: "power1.out" }, 0);
  });

  return (
    <section id="architecture" ref={ref} className="scroll-mt-24 py-24">
      <div className="mx-auto max-w-6xl px-5">
        <SectionHeading eyebrow="How it works" title="Architecture and pipeline"
          text="A modular monolith plus one background worker. PostgreSQL is both the database and the job queue, so there's nothing else to run." />

        <div data-arch className="mt-14 hidden rounded-3xl border border-white/70 bg-white/55 p-4 shadow-soft ring-1 ring-slate-900/5 backdrop-blur-xl md:block lg:p-8">
          <Diagram />
        </div>
        <ol className="mt-10 space-y-3 md:hidden">
          {STACK.map(([t, d]) => (
            <li key={t} data-reveal className="rounded-2xl border border-white/70 bg-white/70 p-4 shadow-soft ring-1 ring-slate-900/5 backdrop-blur">
              <p className="font-semibold text-slate-900">{t}</p>
              <p className="mt-0.5 text-sm text-slate-500">{d}</p>
            </li>
          ))}
        </ol>

        <div className="mt-20 text-center">
          <h3 data-reveal className="text-2xl font-semibold tracking-tight text-slate-900">From a question to an answer</h3>
          <p data-reveal className="mt-2 text-slate-500">Every analysis runs as a background job. Here's exactly what happens, and where.</p>
        </div>
        <div className="mx-auto mt-8 h-1 max-w-4xl overflow-hidden rounded-full bg-slate-900/[0.06]">
          <div data-pipe-bar className="h-full origin-left scale-x-0 rounded-full bg-gradient-to-r from-indigo-500 via-violet-500 to-sky-500" />
        </div>
        <ol data-steps className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.title} data-step className="group rounded-2xl border border-white/70 bg-white/70 p-5 shadow-soft ring-1 ring-slate-900/5 backdrop-blur-xl transition-all duration-300 hover:-translate-y-1 hover:bg-white hover:shadow-lift">
              <div className="flex items-center justify-between">
                <span className="flex size-8 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-500 text-sm font-semibold text-white shadow-md transition-transform duration-300 group-hover:scale-110">{i + 1}</span>
                <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ring-inset ${TAG[s.where]}`}>{s.where}</span>
              </div>
              <h4 className="mt-4 text-lg font-semibold text-slate-900">{s.title}</h4>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-500">{s.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
