import { useState } from "react";
import { REPO_URL } from "../lib/config";
import { Icon, SectionHeading } from "./parts";

function CodeBlock({ lines }: { lines: string[] }) {
  const [copied, setCopied] = useState(false);
  const copy = () =>
    navigator.clipboard?.writeText(lines.join("\n")).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    });
  return (
    <div className="group relative mt-3 overflow-hidden rounded-xl border border-slate-900/[0.06] bg-slate-50/80">
      <button onClick={copy} aria-label="Copy commands"
        className="absolute right-2 top-2 flex items-center gap-1 rounded-lg bg-white/90 px-2 py-1 text-xs font-medium text-slate-500 opacity-0 shadow-soft ring-1 ring-slate-900/5 transition-all hover:text-slate-900 group-hover:opacity-100 focus:opacity-100">
        <Icon name={copied ? "check" : "copy"} className="size-3.5" />{copied ? "Copied" : "Copy"}
      </button>
      <pre className="overflow-x-auto px-4 py-3 font-mono text-[13px] leading-6 text-slate-700">
        {lines.map((l) => <div key={l}><span className="select-none text-indigo-400">$ </span>{l}</div>)}
      </pre>
    </div>
  );
}

const STEPS: { title: string; text: React.ReactNode; code?: string[] }[] = [
  { title: "Install Docker Desktop", text: <>That's the only requirement. A free <span className="font-medium text-slate-700">Groq API key</span> is needed only for typed questions. Auto-insights work without one.</> },
  { title: "Clone the repository", text: "Get the source code.", code: [`git clone ${REPO_URL}.git`, "cd DataPilot"] },
  { title: "Create your settings file", text: <>Defaults work as-is. To use the LLM planner, add your key as <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px]">GROQ_API_KEY</code> in <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px]">.env</code>.</>, code: ["cp .env.example .env"] },
  { title: "Start everything", text: "Builds and starts PostgreSQL, the API, the worker and the frontend. Database migrations run automatically.", code: ["docker compose up --build"] },
  { title: "Open it in your browser", text: <>Go to <span className="font-medium text-slate-700">http://localhost:3000</span>, create an account, upload a file and generate auto-insights. API docs live at <span className="font-medium text-slate-700">http://localhost:8000/docs</span>.</> },
];

const CONFIG: [string, string][] = [
  ["GROQ_API_KEY", "needed for typed questions"],
  ["GROQ_MODEL", "openai/gpt-oss-120b"],
  ["MAX_UPLOAD_MB", "5"],
  ["JWT_SECRET", "set a real value"],
  ["WEB / API port", "3000 / 8000"],
];

export function Setup() {
  return (
    <section id="setup" className="scroll-mt-24 py-24">
      <div className="mx-auto max-w-6xl px-5">
        <SectionHeading eyebrow="Setup" title="Run it on your own machine" text="One command starts the whole stack locally. Your data never leaves your computer." />
        <div className="mt-14 grid gap-6 lg:grid-cols-[1.45fr_1fr]">
          <ol data-reveal className="rounded-3xl border border-white/70 bg-white/70 p-6 shadow-soft ring-1 ring-slate-900/5 backdrop-blur-xl sm:p-8">
            {STEPS.map((s, i) => (
              <li key={s.title} className="relative flex gap-4 pb-7 last:pb-0">
                {i < STEPS.length - 1 && <span className="absolute left-[15px] top-9 h-[calc(100%-2.25rem)] w-px bg-gradient-to-b from-indigo-200 to-transparent" />}
                <span className="relative flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-sm font-semibold text-white shadow-md">{i + 1}</span>
                <div className="min-w-0 flex-1 pt-0.5">
                  <h3 className="font-semibold text-slate-900">{s.title}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-slate-500">{s.text}</p>
                  {s.code && <CodeBlock lines={s.code} />}
                </div>
              </li>
            ))}
          </ol>

          <div className="space-y-6">
            <div data-reveal className="rounded-3xl border border-white/70 bg-white/70 p-6 shadow-soft ring-1 ring-slate-900/5 backdrop-blur-xl">
              <h3 className="font-semibold text-slate-900">Configuration</h3>
              <p className="mt-1 text-sm text-slate-500">All settings live in <code className="font-mono text-[12px]">.env</code>.</p>
              <dl className="mt-4 divide-y divide-slate-900/[0.06] text-sm">
                {CONFIG.map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between gap-4 py-2.5">
                    <dt className="font-mono text-[12.5px] text-slate-700">{k}</dt>
                    <dd className="text-right text-slate-500">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <div data-reveal className="rounded-3xl border border-white/70 bg-white/70 p-6 shadow-soft ring-1 ring-slate-900/5 backdrop-blur-xl">
              <h3 className="font-semibold text-slate-900">Run the tests</h3>
              <p className="mt-1 text-sm text-slate-500">Backend tests run against the Compose database (Linux/macOS paths shown; on Windows use <code className="font-mono text-[12px]">.venv\Scripts</code>).</p>
              <CodeBlock lines={["docker compose up -d db", "cd backend && python -m venv .venv", ".venv/bin/pip install -r requirements.txt", ".venv/bin/python -m pytest"]} />
              <h3 className="mt-6 font-semibold text-slate-900">Frontend development</h3>
              <CodeBlock lines={["cd frontend && npm install", "npm run dev"]} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
