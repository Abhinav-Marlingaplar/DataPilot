import { useEffect, useRef, useState } from "react";
import Backdrop from "../components/Backdrop";
import { Logo } from "../components/ui";
import { REPO_URL } from "../lib/config";
import { revealOnScroll, ScrollTrigger, useGsap } from "../lib/motion";
import Hero from "./Hero";
import { Architecture } from "./Architecture";
import { Ctas, GitHubMark } from "./parts";
import { Setup } from "./Setup";
import { Explainer, Features, Footer, Stats } from "./Sections";
import { DemoVideo, DomainMarquee } from "./Showcase";

const LINKS = [["Demo", "#demo"], ["How it works", "#architecture"], ["Features", "#features"], ["Setup", "#setup"]];

function Nav({ signedIn }: { signedIn: boolean }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 16);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return (
    <header className="fixed inset-x-0 top-0 z-50 px-3 pt-3 sm:px-5">
      <div className={`mx-auto flex h-14 max-w-6xl items-center justify-between rounded-2xl px-4 transition-all duration-500 ${
        scrolled ? "max-w-5xl border border-white/70 bg-white/70 shadow-[0_10px_40px_-15px_rgba(15,23,42,0.2)] ring-1 ring-slate-900/5 backdrop-blur-xl" : "border border-transparent"
      }`}>
        <Logo height="h-9" />
        <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 lg:flex">
          {LINKS.map(([label, href]) => (
            <a key={href} href={href} className="relative transition-colors hover:text-slate-900 after:absolute after:-bottom-1 after:left-0 after:h-px after:w-full after:origin-left after:scale-x-0 after:bg-indigo-500 after:transition-transform hover:after:scale-x-100">{label}</a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <a href={REPO_URL} target="_blank" rel="noreferrer" aria-label="Source code on GitHub"
            className="flex size-9 items-center justify-center rounded-xl text-slate-500 transition-all hover:bg-white/80 hover:text-slate-900 hover:shadow-soft">
            <GitHubMark className="size-[18px]" />
          </a>
          <div className="flex items-center gap-2 max-sm:[&>a:nth-child(2)]:hidden"><Ctas signedIn={signedIn} size="sm" /></div>
        </div>
      </div>
    </header>
  );
}

/** The project showcase page. In the local app it also leads into login / the dashboard; on Vercel it is a public demo page. */
export default function Landing({ signedIn = false }: { signedIn?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useGsap(ref, (g) => {
    revealOnScroll(ref.current!);
    g.to("[data-scroll-bar]", {
      scaleX: 1, ease: "none",
      scrollTrigger: { trigger: document.body, start: "top top", end: "bottom bottom", scrub: 0.2 },
    });
    document.fonts?.ready.then(() => ScrollTrigger.refresh());
  });

  return (
    <div ref={ref}>
      <Backdrop />
      <div data-scroll-bar className="fixed inset-x-0 top-0 z-[60] h-0.5 origin-left scale-x-0 bg-gradient-to-r from-indigo-500 to-violet-500" />
      <Nav signedIn={signedIn} />
      <main>
        <Hero signedIn={signedIn} />
        <DomainMarquee />
        <Stats />
        <DemoVideo />
        <Architecture />
        <Features />
        <Explainer />
        <Setup />
      </main>
      <Footer />
    </div>
  );
}

