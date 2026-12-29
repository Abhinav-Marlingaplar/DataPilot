import { useRef } from "react";
import { REPO_URL } from "../lib/config";
import { ScrollTrigger, useGsap } from "../lib/motion";
import { Card } from "../components/ui";
import { Icon, SectionHeading, type IconName } from "./parts";

const FEATURES: { icon: IconName; title: string; text: string }[] = [
  { icon: "database", title: "Works on any CSV", text: "Healthcare, sports, IoT, HR, server logs. DataPilot reads your columns as they are, with no setup and no schema." },
  { icon: "table", title: "Instant profiling", text: "Types, missing values, unique counts and statistics for every column, the moment you upload." },
  { icon: "sparkle", title: "Ask in plain English", text: "“Top 5 products by revenue” or “monthly trend of sales”. No formulas, no code." },
  { icon: "shield", title: "Numbers you can trust", text: "Every figure is calculated by Pandas from your data. The AI never does the math." },
  { icon: "chart", title: "The right chart, automatically", text: "Bars, lines, pies, histograms, scatter plots and heatmaps, chosen from the shape of your result." },
  { icon: "lock", title: "Private by default", text: "Runs on your machine. The AI sees column names and summary statistics, never your rows." },
];

/** Feeds the cursor position to the .spotlight effect on the card under the pointer. */
function trackPointer(e: React.PointerEvent<HTMLElement>) {
  const card = e.currentTarget.firstElementChild as HTMLElement | null;
  if (!card) return;
  const r = card.getBoundingClientRect();
  card.style.setProperty("--x", `${e.clientX - r.left}px`);
  card.style.setProperty("--y", `${e.clientY - r.top}px`);
}

export function Features() {
  return (
    <section id="features" className="scroll-mt-24 py-24">
      <div className="mx-auto max-w-6xl px-5">
        <SectionHeading eyebrow="Capabilities" title="What DataPilot can do" text="The main features, all implemented and tested in this project." />
        <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <div key={f.title} data-reveal className="h-full" onPointerMove={trackPointer}>
              <Card hover className="spotlight group h-full p-6">
                <div className="flex size-11 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500/10 to-violet-500/10 text-indigo-600 ring-1 ring-inset ring-indigo-500/15 transition-all duration-300 group-hover:rotate-3 group-hover:scale-110 group-hover:from-indigo-500 group-hover:to-violet-500 group-hover:text-white">
                  <Icon name={f.icon} />
                </div>
                <h3 className="mt-5 text-lg font-semibold text-slate-900">{f.title}</h3>
                <p className="mt-2 leading-relaxed text-slate-500">{f.text}</p>
              </Card>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

const PLAN: [string, string][] = [
  ["0", "{"],
  ["1", '  <k>"operation"</k>: <s>"aggregate"</s>,'],
  ["1", '  <k>"group_by"</k>: [<s>"department"</s>],'],
  ["1", '  <k>"metrics"</k>: ['],
  ["2", '    { <k>"func"</k>: <s>"mean"</s>, <k>"column"</k>: <s>"salary"</s> }'],
  ["1", "  ],"],
  ["1", '  <k>"filters"</k>: []'],
  ["0", "}"],
];
const GUARANTEES = ["Columns exist", "Types match", "Safe to run"];
const FLOW = ["Your question", "Plan (JSON)", "Validation", "Pandas", "Chart"];
const colour = (line: string) =>
  line.replace(/<k>(.*?)<\/k>/g, '<span class="text-indigo-600">$1</span>').replace(/<s>(.*?)<\/s>/g, '<span class="text-emerald-600">$1</span>');

export function Explainer() {
  const ref = useRef<HTMLElement>(null);
  useGsap(ref, (g) => {
    g.set("[data-code-line],[data-guarantee]", { opacity: 0, x: -12 });
    g.timeline({ scrollTrigger: { trigger: "[data-code]", start: "top 75%", end: "bottom 55%", scrub: 0.6 } })
      .to("[data-code-line]", { opacity: 1, x: 0, stagger: 0.3, ease: "none" })
      .to("[data-guarantee]", { opacity: 1, x: 0, stagger: 0.3, ease: "none" });
  });
  return (
    <section id="safe" ref={ref} className="scroll-mt-24 py-24">
      <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 lg:grid-cols-2">
        <div>
          <p data-reveal className="inline-flex items-center gap-2 rounded-full border border-indigo-200/60 bg-white/60 px-3.5 py-1 text-xs font-semibold uppercase tracking-widest text-indigo-600 shadow-soft backdrop-blur"><span className="size-1.5 rounded-full bg-indigo-500" />Safe by design</p>
          <h2 data-reveal className="mt-3 text-balance text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">The AI plans.<br />Pandas calculates.</h2>
          <p data-reveal className="mt-4 text-lg leading-relaxed text-slate-500">
            Most “chat with your data” tools let an AI write and run code. DataPilot never does. The AI only describes what to compute, and deterministic code does the rest.
          </p>
          <ul className="mt-8 space-y-4">
            {[
              ["The AI writes a plan, never code", "No SQL, no Python, nothing arbitrary is ever executed."],
              ["Every plan is checked first", "Column names and types are validated against your real data before anything runs."],
              ["The AI never sees your rows", "Only column names and summary statistics are shared, and you can run without an AI key at all."],
            ].map(([t, d]) => (
              <li key={t} data-reveal className="flex gap-3">
                <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-emerald-600"><Icon name="check" className="size-3.5" /></span>
                <p className="text-slate-500"><span className="font-semibold text-slate-900">{t}.</span> {d}</p>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <div data-code className="rounded-2xl border border-white/70 bg-white/75 p-6 font-mono text-[13px] leading-7 shadow-[0_30px_80px_-40px_rgba(79,70,229,0.4)] ring-1 ring-slate-900/5 backdrop-blur-xl">
            <p className="mb-3 font-sans text-xs font-medium uppercase tracking-wide text-slate-400">“Average salary by department” becomes</p>
            {PLAN.map(([, line], i) => (
              <div key={i} data-code-line className="whitespace-pre text-slate-500" dangerouslySetInnerHTML={{ __html: colour(line) }} />
            ))}
            <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4 font-sans">
              {GUARANTEES.map((g) => (
                <span key={g} data-guarantee className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
                  <Icon name="check" className="size-3" />{g}
                </span>
              ))}
            </div>
          </div>
          <div data-reveal className="mt-5 flex flex-wrap items-center justify-center gap-1.5 text-[13px] text-slate-500">
            {FLOW.map((f, i) => (
              <span key={f} className="flex items-center gap-1.5">
                <span className="rounded-lg bg-white px-2.5 py-1 font-medium shadow-soft ring-1 ring-inset ring-slate-200 transition-colors hover:text-indigo-600">{f}</span>
                {i < FLOW.length - 1 && <Icon name="arrow" className="size-4 text-slate-300" />}
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

const STATS = [
  { value: 8, label: "analysis operations" },
  { value: 6, label: "chart types" },
  { value: 0, label: "raw rows sent to the LLM" },
  { value: 38, label: "backend tests" },
];

export function Stats() {
  const ref = useRef<HTMLElement>(null);
  useGsap(ref, (g) => {
    g.utils.toArray<HTMLElement>("[data-count]", ref.current!).forEach((el) => {
      const target = Number(el.dataset.count);
      const o = { n: 0 };
      ScrollTrigger.create({
        trigger: el, start: "top 90%", once: true,
        onEnter: () => g.to(o, { n: target, duration: 1.4, ease: "power2.out", onUpdate: () => { el.textContent = String(Math.round(o.n)); } }),
      });
    });
  });
  return (
    <section ref={ref} className="px-5 py-6">
      <p data-reveal className="mb-5 text-center text-sm font-semibold uppercase tracking-widest text-indigo-600">Project at a glance</p>
      <div className="mx-auto grid max-w-5xl grid-cols-2 gap-y-8 rounded-3xl border border-white/70 bg-white/60 px-5 py-10 text-center shadow-soft ring-1 ring-slate-900/5 backdrop-blur-xl md:grid-cols-4 md:divide-x md:divide-slate-900/[0.06]">
        {STATS.map((s) => (
          <div key={s.label} data-reveal>
            <p className="bg-gradient-to-br from-indigo-600 to-violet-500 bg-clip-text text-5xl font-semibold tracking-tight text-transparent"><span data-count={s.value}>{s.value}</span></p>
            <p className="mt-2 text-sm text-slate-500">{s.label}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-slate-900/[0.06] bg-white/40 py-12 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-5 text-sm text-slate-500">
        <div>
          <img src="/datapilot-horizontal.svg" alt="DataPilot" className="mb-2 h-8 w-auto" />
          <p className="mt-1">A personal project: AI-assisted data analysis that runs on your machine.</p>
        </div>
        <nav className="flex flex-wrap gap-6">
          {[["Demo", "#demo"], ["How it works", "#architecture"], ["Features", "#features"], ["Setup", "#setup"]].map(([l, h]) => (
            <a key={h} href={h} className="transition-colors hover:text-indigo-600">{l}</a>
          ))}
          <a href={REPO_URL} target="_blank" rel="noreferrer" className="transition-colors hover:text-indigo-600">GitHub</a>
        </nav>
        <p className="w-full border-t border-slate-900/[0.06] pt-6 text-xs text-slate-400">© {new Date().getFullYear()} DataPilot · Open source · Built with React, FastAPI, Pandas, PostgreSQL and Groq</p>
      </div>
    </footer>
  );
}

