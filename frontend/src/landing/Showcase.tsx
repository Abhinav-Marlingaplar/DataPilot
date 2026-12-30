import { useRef, useState } from "react";
import { DEMO_VIDEO_POSTER, DEMO_VIDEO_URL, videoSource } from "../lib/config";
import { useGsap } from "../lib/motion";
import { SectionHeading } from "./parts";

const DOMAINS = ["Healthcare", "Finance", "Sports", "Education", "IoT sensors", "Retail", "Logistics", "HR & people", "Server logs", "Weather", "Marketing", "Energy"];

/** An endless strip of the kinds of data DataPilot handles. */
export function DomainMarquee() {
  const items = [...DOMAINS, ...DOMAINS];
  return (
    <section className="pb-10">
      <p className="mb-5 text-center text-sm font-medium text-slate-400">Built for tabular data from any field</p>
      <div className="marquee-mask overflow-hidden">
        <div className="marquee flex w-max gap-3">
          {items.map((d, i) => (
            <span key={i} className="whitespace-nowrap rounded-full border border-white/70 bg-white/60 px-4 py-2 text-sm font-medium text-slate-600 shadow-soft ring-1 ring-slate-900/5 backdrop-blur transition-colors hover:text-indigo-600">
              {d}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}

function Player({ onClose }: { onClose: () => void }) {
  const src = videoSource(DEMO_VIDEO_URL)!;
  return src.kind === "embed" ? (
    <iframe className="absolute inset-0 size-full" src={src.src} title="DataPilot demo" allow="autoplay; fullscreen; picture-in-picture" allowFullScreen />
  ) : (
    <video className="absolute inset-0 size-full bg-black object-contain" src={src.src} poster={DEMO_VIDEO_POSTER || undefined} controls autoPlay playsInline onEnded={onClose} />
  );
}

/** The poster shown before playing: a calm, stylised glimpse of the product with a play button. */
function Poster({ ready, onPlay }: { ready: boolean; onPlay: () => void }) {
  return (
    <button
      type="button"
      onClick={ready ? onPlay : undefined}
      aria-label={ready ? "Play the demo video" : "Demo video coming soon"}
      className={`group absolute inset-0 flex size-full items-center justify-center overflow-hidden ${ready ? "cursor-pointer" : "cursor-default"}`}
    >
      {DEMO_VIDEO_POSTER ? (
        <img src={DEMO_VIDEO_POSTER} alt="" className="absolute inset-0 size-full object-cover transition-transform duration-700 group-hover:scale-[1.03]" />
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-indigo-50 via-white to-sky-50">
          <div className="bg-grid absolute inset-0 opacity-70" />
          {/* stylised app glimpse */}
          <div className="absolute inset-x-[8%] top-[12%] bottom-[12%] flex gap-[3%] opacity-80 transition-transform duration-700 group-hover:scale-[1.02]">
            <div className="hidden w-[18%] flex-col gap-3 rounded-2xl bg-white/80 p-4 shadow-soft ring-1 ring-slate-900/5 sm:flex">
              <div className="h-3 w-2/3 rounded-full bg-indigo-200" />
              {[0, 1, 2, 3].map((i) => <div key={i} className="h-2.5 rounded-full bg-slate-100" />)}
            </div>
            <div className="flex flex-1 flex-col gap-[4%]">
              <div className="flex h-[16%] items-center gap-3 rounded-2xl bg-white/90 px-4 shadow-soft ring-1 ring-slate-900/5">
                <div className="size-3 rounded-full bg-indigo-400" />
                <div className="h-2.5 w-1/2 rounded-full bg-slate-200" />
              </div>
              <div className="flex flex-1 items-end gap-[4%] rounded-2xl bg-white/90 p-[4%] shadow-soft ring-1 ring-slate-900/5">
                {[55, 80, 45, 95, 70, 62].map((h, i) => (
                  <div key={i} className="flex-1 rounded-t-lg bg-gradient-to-t from-indigo-400 to-violet-300" style={{ height: `${h}%` }} />
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgb(255_255_255/0.75),rgb(255_255_255/0.15)_45%,transparent_70%)]" />

      <div className="relative flex flex-col items-center">
        <span className="relative flex size-20 items-center justify-center">
          {ready && <span className="ping-soft absolute inset-0 rounded-full bg-white/70" />}
          <span className="relative flex size-20 items-center justify-center rounded-full bg-white/90 text-indigo-600 shadow-[0_20px_50px_-15px_rgba(79,70,229,0.6)] ring-1 ring-white backdrop-blur transition-transform duration-300 group-hover:scale-110">
            <svg className="ml-1 size-7" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13a1 1 0 001.5.86l10.5-6.5a1 1 0 000-1.72L9.5 4.64A1 1 0 008 5.5z" /></svg>
          </span>
        </span>
        <span className="mt-5 rounded-full bg-white/85 px-4 py-1.5 text-sm font-medium text-slate-700 shadow-soft ring-1 ring-slate-900/5 backdrop-blur">
          {ready ? "Watch the walkthrough" : "Demo video coming soon"}
        </span>
      </div>
    </button>
  );
}

/** The demo video section. The frame tilts up into place as it scrolls into view; the video loads only on click. */
export function DemoVideo() {
  const ref = useRef<HTMLElement>(null);
  const [playing, setPlaying] = useState(false);
  const ready = !!videoSource(DEMO_VIDEO_URL);

  useGsap(ref, (g) => {
    g.fromTo("[data-video-frame]",
      { rotationX: 22, scale: 0.88, y: 60, transformPerspective: 1400, transformOrigin: "50% 0%" },
      { rotationX: 0, scale: 1, y: 0, ease: "none", scrollTrigger: { trigger: "[data-video-frame]", start: "top 95%", end: "top 30%", scrub: 0.6 } });
  });

  return (
    <section id="demo" ref={ref} className="scroll-mt-24 py-24">
      <div className="mx-auto max-w-6xl px-5">
        <SectionHeading eyebrow="Demo" title="See DataPilot in action" text="A short walkthrough: upload a file, ask questions in plain English or generate auto-insights, and see the answers arrive with charts." />
        <div data-video-frame className="mx-auto mt-14 max-w-5xl">
          <div className="glow-border rounded-[1.9rem] p-px shadow-[0_40px_120px_-40px_rgba(79,70,229,0.45)]">
            <div className="rounded-[1.85rem] bg-white/85 p-2.5 backdrop-blur-xl">
              <div className="flex items-center gap-2 px-3 pb-2.5 pt-1">
                {["bg-rose-300", "bg-amber-300", "bg-emerald-300"].map((c) => <span key={c} className={`size-3 rounded-full ${c}`} />)}
                <span className="mx-auto rounded-lg bg-slate-100/80 px-16 py-1 text-xs text-slate-400">localhost:3000</span>
                <span className="w-12" />
              </div>
              <div className="relative aspect-video overflow-hidden rounded-[1.3rem] bg-slate-100 ring-1 ring-slate-900/5">
                {playing && ready ? <Player onClose={() => setPlaying(false)} /> : <Poster ready={ready} onPlay={() => setPlaying(true)} />}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
