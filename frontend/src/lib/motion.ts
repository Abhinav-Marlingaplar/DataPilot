import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useEffect, type RefObject } from "react";

gsap.registerPlugin(ScrollTrigger);
export { gsap, ScrollTrigger };

/**
 * Runs `setup` in a gsap.context scoped to `ref` (so selectors only match inside it, and everything is
 * cleaned up on unmount). Nothing runs when the user prefers reduced motion; CSS only hides elements
 * (see index.css) when motion is allowed, so reduced-motion users simply see the final state.
 */
export function useGsap(ref: RefObject<HTMLElement | null>, setup: (g: typeof gsap) => void | (() => void), deps: unknown[] = []) {
  useEffect(() => {
    if (!ref.current) return;
    const mm = gsap.matchMedia();
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      let cleanup: void | (() => void);
      const ctx = gsap.context(() => { cleanup = setup(gsap); }, ref);
      return () => { cleanup?.(); ctx.revert(); };
    });
    return () => mm.revert();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}

/** Fades elements marked data-reveal up into place as they scroll into view. */
export function revealOnScroll(root: HTMLElement, selector = "[data-reveal]") {
  const els = gsap.utils.toArray<HTMLElement>(selector, root);
  ScrollTrigger.batch(els, {
    start: "top 90%",
    once: true,
    onEnter: (batch) =>
      gsap.to(batch, { opacity: 1, y: 0, duration: 0.8, ease: "power3.out", stagger: 0.09, overwrite: true }),
  });
}
