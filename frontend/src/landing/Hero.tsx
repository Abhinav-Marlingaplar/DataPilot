import { useRef, useState } from "react";
import { useGsap } from "../lib/motion";
import { Ctas, Icon } from "./parts";

const EXAMPLES = [
  {
    q: "Average salary by department", kind: "bar" as const,
    data: [{ l: "Engineering", v: 98 }, { l: "Design", v: 82 }, { l: "Sales", v: 74 }, { l: "Operations", v: 66 }],
    caption: "Highest: Engineering (98k) · lowest: Operations (66k)",
  },
  {
    q: "Monthly trend of sales", kind: "line" as const,
    data: [{ l: "Jan", v: 30 }, { l: "Feb", v: 42 }, { l: "Mar", v: 38 }, { l: "Apr", v: 55 }, { l: "May", v: 61 }, { l: "Jun", v: 74 }],
    caption: "Peak: Jun (74) · up 147% since January",
  },
];

const CHIPS = ["Planned by AI", "Validated against your columns", "Calculated with Pandas"];

function linePoints(data: { v: number }[]) {
  const max = Math.max(...data.map((d) => d.v));
  return data.map((d, i) => [12 + (i * 316) / (data.length - 1), 104 - (d.v / max) * 88] as const);
}

/** A looping product demo: a question is typed, the plan is validated, the answer draws itself. */
function HeroMock() {
  const ref = useRef<HTMLDivElement>(null);
  const [idx, setIdx] = useState(0);
  const ex = EXAMPLES[idx];
  const pts = linePoints(ex.data);
  const path = pts.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join(" ");
  const max = Math.max(...ex.data.map((d) => d.v));

  useGsap(ref, (g) => {
    const root = ref.current!;
    const q = root.querySelector<HTMLElement>("[data-q]")!;
    const has = (s: string) => root.querySelector(s) !== null;
    const typed = { n: 0 };
    const tl = g.timeline({ onComplete: () => setIdx((i) => (i + 1) % EXAMPLES.length) });

    tl.call(() => { q.textContent = ""; })
      .set("[data-card]", { opacity: 1 })
      .set("[data-chip]", { opacity: 0, scale: 0.85, y: 6 })
      .set("[data-caption]", { opacity: 0, y: 6 })
      .to(typed, {
        n: ex.q.length, duration: ex.q.length * 0.04, ease: "none", delay: 0.4,
        onUpdate: () => { q.textContent = ex.q.slice(0, Math.round(typed.n)); },
      })
      .to("[data-chip]", { opacity: 1, scale: 1, y: 0, duration: 0.45, ease: "back.out(2)", stagger: 0.32 }, "+=0.25");

    if (has("[data-bar]")) {
      tl.set("[data-bar]", { scaleY: 0, transformOrigin: "bottom" }).set("[data-val]", { opacity: 0 })
        .to("[data-bar]", { scaleY: 1, duration: 0.9, ease: "power3.out", stagger: 0.12 }, "-=0.2")
        .to("[data-val]", { opacity: 1, duration: 0.4, stagger: 0.12 }, "-=0.6");
    } else {
      tl.set("[data-line]", { strokeDashoffset: 1 }).set("[data-area],[data-dot]", { opacity: 0 })
        .to("[data-line]", { strokeDashoffset: 0, duration: 1.3, ease: "power2.inOut" }, "-=0.2")
        .to("[data-area]", { opacity: 1, duration: 0.8 }, "-=0.6")
        .to("[data-dot]", { opacity: 1, duration: 0.3, stagger: 0.08 }, "-=1");
    }
    tl.to("[data-caption]", { opacity: 1, y: 0, duration: 0.5 }, "-=0.2")
      .to("[data-card]", { opacity: 0, duration: 0.45, ease: "power1.in" }, "+=2.4");
  }, [idx]);

  return (
    <div ref={ref} data-tilt className="relative">
      <div className="glow-border rounded-[1.6rem] p-px shadow-[0_30px_90px_-30px_rgba(79,70,229,0.45)]">
      <div data-card className="rounded-[1.55rem] bg-white/90 p-5 backdrop-blur-xl">
        <div className="mb-4 flex items-center gap-1.5">
          {[0, 1, 2].map((i) => <span key={i} className="size-2.5 rounded-full bg-slate-200" />)}
          <span className="ml-3 text-xs font-medium text-slate-400">employees.csv · 1,240 rows</span>
        </div>

        <div className="flex items-center gap-2.5 rounded-xl bg-slate-50 px-3.5 py-3 ring-1 ring-inset ring-slate-200">
          <Icon name="sparkle" className="size-4 shrink-0 text-indigo-500" />
          <span data-q className="min-h-5 text-sm font-medium text-slate-800" />
          <span className="-ml-1.5 h-4 w-px animate-pulse bg-indigo-500" />
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {CHIPS.map((c) => (
            <span key={c} data-chip className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/15">
              <Icon name="check" className="size-3" />{c}
            </span>
          ))}
        </div>

        <div className="mt-5 h-40">
          {ex.kind === "bar" ? (
            <div className="flex h-full items-end gap-3">
              {ex.data.map((d) => (
                <div key={d.l} className="flex h-full flex-1 flex-col justify-end">
                  <span data-val className="mb-1 text-center text-xs font-semibold tabular-nums text-slate-600">{d.v}k</span>
                  <div data-bar className="rounded-t-lg bg-gradient-to-t from-indigo-500 to-violet-400" style={{ height: `${(d.v / max) * 78}%` }} />
                  <span className="mt-1.5 truncate text-center text-[11px] text-slate-400">{d.l}</span>
                </div>
              ))}
            </div>
          ) : (
            <svg viewBox="0 0 340 116" className="h-full w-full" preserveAspectRatio="none">
              <defs>
                <linearGradient id="hero-area" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#6366f1" stopOpacity="0.22" />
                  <stop offset="100%" stopColor="#6366f1" stopOpacity="0" />
                </linearGradient>
              </defs>
              <path data-area d={`${path} L328 116 L12 116 Z`} fill="url(#hero-area)" />
              <path data-line d={path} pathLength={1} strokeDasharray={1} strokeDashoffset={1} fill="none" stroke="#6366f1" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
              {pts.map(([x, y], i) => <circle key={i} data-dot cx={x} cy={y} r="3.5" fill="white" stroke="#6366f1" strokeWidth="2" vectorEffect="non-scaling-stroke" />)}
            </svg>
          )}
        </div>
        <p data-caption className="mt-3 text-sm text-slate-500">{ex.caption}</p>
      </div>
      </div>

      <div className="animate-float absolute -right-3 -top-5 hidden rounded-2xl border border-slate-200/80 bg-white px-4 py-2.5 shadow-lg sm:block">
        <p className="text-xl font-semibold leading-none text-slate-900">8</p>
        <p className="mt-1 text-[11px] text-slate-500">analysis operations</p>
      </div>
      <div className="animate-float absolute -bottom-9 -left-10 hidden items-center gap-2 rounded-2xl border border-slate-200/80 bg-white px-4 py-2.5 shadow-lg [animation-delay:-2s] sm:flex">
        <span className="flex size-7 items-center justify-center rounded-full bg-emerald-50 text-emerald-600"><Icon name="lock" className="size-3.5" /></span>
        <p className="text-xs font-medium text-slate-600">Rows never leave<br />your machine</p>
      </div>
    </div>
  );
}

export default function Hero({ signedIn }: { signedIn: boolean }) {
  const ref = useRef<HTMLElement>(null);

  useGsap(ref, (g) => {
    g.set("[data-word]", { yPercent: 110 });
    g.timeline({ defaults: { ease: "power4.out" } })
      .to("[data-word]", { yPercent: 0, opacity: 1, duration: 1, stagger: 0.08, delay: 0.15 })
      .fromTo("[data-hero]", { y: 20 }, { y: 0, opacity: 1, duration: 0.8, stagger: 0.1 }, "-=0.6");

    g.to("[data-tilt]", {
      yPercent: -8, ease: "none",
      scrollTrigger: { trigger: ref.current, start: "top top", end: "bottom top", scrub: true },
    });

    // The demo card gently follows the pointer.
    const card = ref.current!.querySelector<HTMLElement>("[data-tilt]")!;
    g.set(card, { transformPerspective: 1000 });
    const rx = g.quickTo(card, "rotationX", { duration: 0.8, ease: "power3" });
    const ry = g.quickTo(card, "rotationY", { duration: 0.8, ease: "power3" });
    const move = (e: PointerEvent) => {
      ry((e.clientX / window.innerWidth - 0.5) * 8);
      rx(-(e.clientY / window.innerHeight - 0.5) * 6);
    };
    window.addEventListener("pointermove", move);
    return () => window.removeEventListener("pointermove", move);
  });

  const word = (w: string, accent = false) => (
    <span className="inline-block overflow-hidden pb-2 align-bottom">
      <span data-word className={`inline-block ${accent ? "bg-gradient-to-r from-indigo-600 via-violet-500 to-sky-500 bg-clip-text text-transparent" : ""}`}>{w}</span>
    </span>
  );

  return (
    <section ref={ref} className="relative pb-20 pt-36 sm:pt-44">

      <div className="mx-auto grid max-w-6xl items-center gap-16 px-5 lg:grid-cols-[1.05fr_1fr]">
        <div>
          <div data-hero className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/80 bg-white/60 px-3.5 py-1.5 text-sm text-slate-600 shadow-soft ring-1 ring-slate-900/5 backdrop-blur">
            <span className="relative flex size-2"><span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-400 opacity-60" /><span className="relative inline-flex size-2 rounded-full bg-emerald-500" /></span>
            Personal project · Open source
          </div>
          <h1 className="text-balance text-5xl font-semibold leading-[1.04] tracking-[-0.035em] text-slate-900 sm:text-[4.25rem]">
            {word("Ask")} {word("your")} {word("data")}<br />{word("anything.", true)}
          </h1>
          <p data-hero className="mt-6 max-w-lg text-lg leading-relaxed text-slate-500">
            DataPilot is a full-stack project for exploring spreadsheets and JSON data in plain English. An LLM plans each analysis, Pandas computes every number, and the right chart is picked automatically.
          </p>
          <div data-hero className="mt-9 flex flex-wrap items-center gap-3"><Ctas signedIn={signedIn} /></div>
          <p data-hero className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-400">
            <a href="#architecture" className="transition-colors hover:text-indigo-600">Architecture ↓</a>
            <a href="#setup" className="transition-colors hover:text-indigo-600">Setup guide ↓</a>
          </p>
        </div>
        <div data-hero><HeroMock /></div>
      </div>
    </section>
  );
}
