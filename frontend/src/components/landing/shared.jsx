// Shared pieces for the landing sections (Booked layout, Txtit accent). Every section imports from here.
import { useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";

// Inline bilingual strings: const s = useStrings({ en: {...}, zh: {...} })
export const useStrings = (dict) => {
  const { lang } = useT();
  return lang === "zh" ? { ...dict.en, ...dict.zh } : dict.en;
};

// Small mono uppercase label, like Booked's "HOW IT WORKS" / "STEP 01"
export const Eyebrow = ({ children, dark = false, className = "" }) => (
  <p className={`lp-mono text-[12px] font-normal uppercase tracking-[0.08em] ${dark ? "text-white/55" : "text-[rgb(99,109,122)]"} ${className}`}>{children}</p>
);

// The Txtit mark: the owner's "T" (top bar + stem with a cut-off corner), in the vermilion accent
export const T_PATH = "M6 0H407a6 6 0 0 1 6 6V122a6 6 0 0 1-6 6H282V309L196 396H138a6 6 0 0 1-6-6V128H6a6 6 0 0 1-6-6V6a6 6 0 0 1 6-6Z";
export const Mark = ({ size = 22, color = "#D4401D", className = "" }) => (
  <svg viewBox="0 0 413 396" width={size * 1.043} height={size} className={`shrink-0 ${className}`} aria-hidden="true" focusable="false">
    <path d={T_PATH} fill={color} />
  </svg>
);

// The wordmark: the T + "Txtit" in Geist semibold, charcoal (white on dark backgrounds)
export const Wordmark = ({ light = false, size = 20 }) => (
  <span className={`inline-flex items-center font-semibold tracking-[-0.035em] ${light ? "text-white" : "text-ink"}`} style={{ fontSize: size, gap: size * 0.4, lineHeight: 1 }}>
    <Mark size={size * 0.95} /> Txtit
  </span>
);

// Adds .is-in to elements with .lp-reveal inside `ref` when they scroll into view
export const useReveal = () => {
  const ref = useRef(null);
  useEffect(() => {
    const root = ref.current;
    if (!root) return undefined;
    const els = root.querySelectorAll(".lp-reveal");
    if (!("IntersectionObserver" in window)) {
      els.forEach((e) => e.classList.add("is-in"));
      return undefined;
    }
    const io = new IntersectionObserver((entries) => entries.forEach((en) => en.isIntersecting && en.target.classList.add("is-in")),
      { rootMargin: "0px 0px -10% 0px", threshold: 0.15 });
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, []);
  return ref;
};

// Cycles 0..n-1 every `ms` (pauses for reduced motion)
export const useCycle = (n, ms) => {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return undefined;
    const id = setInterval(() => setI((k) => (k + 1) % n), ms);
    return () => clearInterval(id);
  }, [n, ms]);
  return [i, setI];
};

// The section container Booked uses: max-w-none, px-5 sm:px-8 lg:px-12 2xl:px-16
export const Container = ({ children, className = "" }) => <div className={`mx-auto w-full max-w-none px-5 sm:px-8 lg:px-12 2xl:px-16 ${className}`}>{children}</div>;
