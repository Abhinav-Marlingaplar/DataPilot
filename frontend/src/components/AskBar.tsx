import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { Button, ErrorBanner } from "./ui";

/**
 * The two ways to analyse a dataset: type a question (needs a Groq key on the server)
 * or generate auto-insights (always available). `onStarted` runs after the jobs have been queued.
 */
export default function AskBar({ datasetId, onStarted }: { datasetId: string; onStarted: () => void }) {
  const meta = useLoad(() => api.meta(), []);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState<"ask" | "insights" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const aiReady = meta.data?.ai_enabled ?? false;

  async function run(kind: "ask" | "insights", action: () => Promise<unknown>) {
    setError(null);
    setBusy(kind);
    try {
      await action();
      if (kind === "ask") setQuestion("");
      onStarted();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  }

  const ask = (e: FormEvent) => {
    e.preventDefault();
    if (question.trim().length >= 3) run("ask", () => api.askQuestion(datasetId, question.trim()));
  };

  return (
    <div className="space-y-3">
      <form onSubmit={ask} className="flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <svg className="pointer-events-none absolute left-3.5 top-1/2 size-[18px] -translate-y-1/2 text-indigo-400" viewBox="0 0 24 24" fill="currentColor"><path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3z" /></svg>
          <input
            value={question} onChange={(e) => setQuestion(e.target.value)} disabled={!aiReady} maxLength={500}
            placeholder={aiReady ? "Ask a question about this data…" : "Typed questions need a Groq API key"}
            className="w-full rounded-xl border-0 bg-white py-3 pl-10 pr-4 text-sm text-slate-800 shadow-soft ring-1 ring-inset ring-slate-200 transition-shadow placeholder:text-slate-400 hover:ring-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:cursor-not-allowed disabled:bg-slate-50"
          />
        </div>
        <Button type="submit" loading={busy === "ask"} disabled={!aiReady || question.trim().length < 3 || busy !== null} className="sm:w-28">Ask</Button>
        <Button type="button" variant="secondary" loading={busy === "insights"} disabled={busy !== null} onClick={() => run("insights", () => api.autoInsights(datasetId))}>
          Auto-insights
        </Button>
      </form>
      {!aiReady && meta.data && (
        <p className="text-sm text-slate-400">Add <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px]">GROQ_API_KEY</code> to <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px]">.env</code> to ask your own questions. Auto-insights work without it.</p>
      )}
      <ErrorBanner message={error} />
    </div>
  );
}
