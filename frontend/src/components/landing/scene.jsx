// The scene kit: every landing visual is a short coded motion graphic (an explainer "film"), not a copy of the app UI.
// All scenes share this stage, palette, easing and card style so they read as one piece of motion design.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useInView, useReducedMotion } from "motion/react";

export const C = {
  ink: "#27292D",
  body: "#505761",
  mute: "#8A9099",
  faint: "#A3A9B1",
  line: "#E6E8EB",
  mist: "#F5F6F8",
  fog: "#EDEFF2",
  white: "#FFFFFF",
  seal: "#D4401D", // the one accent: each scene's key moment
  sealSoft: "#FBE7E1",
  green: "#3F8F67", // only for a buyer's "yes" if a scene needs it
};

// Motion language: calm, precise, no bounce
export const EASE = [0.22, 1, 0.36, 1];
export const SPRING = { type: "spring", stiffness: 140, damping: 22, mass: 0.9 };
export const T = (duration = 0.6, delay = 0) => ({ duration, delay, ease: EASE });

export const CARD = {
  background: C.white,
  border: `1px solid ${C.line}`,
  borderRadius: 14,
  boxShadow: "0 1px 2px rgba(39,41,45,0.06), 0 12px 32px -16px rgba(39,41,45,0.22)",
};

export const STAGE_W = 900;
export const STAGE_H = 560;

// A fixed 900×560 stage, scaled to the width it is given (keeps type and motion identical at every size).
export function Stage({ children, className = "", label }) {
  const outer = useRef(null);
  const [scale, setScale] = useState(1);
  useLayoutEffect(() => {
    const el = outer.current;
    if (!el) return undefined;
    const fit = () => setScale(el.clientWidth / STAGE_W);
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return (
    <div ref={outer} className={`relative w-full overflow-hidden ${className}`} style={{ aspectRatio: `${STAGE_W} / ${STAGE_H}` }}
      role="img" aria-label={label}>
      <div aria-hidden="true" style={{ position: "absolute", left: 0, top: 0, width: STAGE_W, height: STAGE_H, transform: `scale(${scale})`,
        transformOrigin: "0 0", background: C.mist,
        backgroundImage: `radial-gradient(${C.line} 1px, transparent 1px)`, backgroundSize: "22px 22px" }}>
        {children}
      </div>
    </div>
  );
}

// Loop driver: returns a step counter that advances through `steps` (ms per step) while the scene is on screen,
// then restarts. Reduced motion: stays on the final step (the finished picture).
export function useTimeline(steps, { loop = true, active = true } = {}) {
  const ref = useRef(null);
  const inView = useInView(ref, { amount: 0.35 });
  const reduce = useReducedMotion();
  const [step, setStep] = useState(reduce ? steps.length : 0);
  const [run, setRun] = useState(0); // bumps each loop so children can key on it
  useEffect(() => {
    if (reduce || !inView || !active) return undefined;
    if (step >= steps.length) {
      if (!loop) return undefined;
      const id = setTimeout(() => { setStep(0); setRun((r) => r + 1); }, 2200);
      return () => clearTimeout(id);
    }
    const id = setTimeout(() => setStep((s) => s + 1), steps[step]);
    return () => clearTimeout(id);
  }, [step, inView, active, reduce, loop, steps]);
  // restart from the top when it comes back on screen
  useEffect(() => { if (inView && !reduce) { setStep(0); setRun((r) => r + 1); } }, [inView, reduce]);
  return { ref, step, run, reduce };
}

// Small label text used inside scenes (Geist, quiet)
export const Small = ({ children, style }) => (
  <span style={{ fontSize: 13, color: C.mute, letterSpacing: "-0.005em", ...style }}>{children}</span>
);
