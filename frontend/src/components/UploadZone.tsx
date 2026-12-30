import { useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { ACCEPTED_FILES, ACCEPTED_HINT } from "../lib/config";
import { ErrorBanner, Spinner } from "./ui";

export default function UploadZone() {
  const navigate = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File | undefined) {
    if (!file) return;
    setError(null);
    setBusy(true);
    try {
      const ds = await api.uploadDataset(file);
      navigate(`/app/datasets/${ds.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed.");
      setBusy(false);
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    upload(e.dataTransfer.files[0]);
  }

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => !busy && input.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !busy && input.current?.click()}
        role="button"
        tabIndex={0}
        className={`group flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-all duration-300 ${
          dragging ? "scale-[1.01] border-indigo-400 bg-indigo-50" : "border-slate-200 bg-white hover:border-indigo-300 hover:bg-indigo-50/40"
        }`}
      >
        {busy ? (
          <>
            <Spinner className="size-8 text-indigo-600" />
            <p className="mt-4 text-sm font-medium text-slate-700">Uploading and profiling your data…</p>
          </>
        ) : (
          <>
            <div className="flex size-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-500 transition-all duration-300 group-hover:-translate-y-1 group-hover:bg-indigo-600 group-hover:text-white group-hover:shadow-lift">
              <svg className="size-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 16V4m0 0L8 8m4-4l4 4M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" />
              </svg>
            </div>
            <p className="mt-4 text-[15px] font-medium text-slate-800">
              <span className="text-indigo-600">Click to upload</span> or drag a file here
            </p>
            <p className="mt-1 text-sm text-slate-400">{ACCEPTED_HINT} · up to 5 MB</p>
          </>
        )}
        <input ref={input} type="file" accept={ACCEPTED_FILES} hidden onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
      </div>
      <ErrorBanner message={error} />
    </div>
  );
}
