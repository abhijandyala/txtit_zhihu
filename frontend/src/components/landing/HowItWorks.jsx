// "How it works": Booked's scroll-driven story. Four step texts on the left (lg:col-span-4, each 80vh tall,
// vertically centred); on the right (lg:col-span-8) a sticky app window at top max(112px, 50vh - 230px) that shows
// the active step's panel. The active step is the one whose block contains the viewport's centre line. The new panel
// fades in (opacity, 500 ms); the old one is unmounted at once, exactly as Booked does it. Below lg the stage is gone
// and each step carries its own app window under its text.
import { useEffect, useRef, useState } from "react";
import { BookOpenCheck, Mail, PhoneCall, Search } from "lucide-react";
import { useReveal, useStrings, Container } from "./shared";

const LG = "(min-width: 1024px)";

// Booked's mono label: 12px Geist Mono, 0.08em, uppercase, rgb(99,109,122)
const Label = ({ children, className = "" }) => (
  <span className={`lp-mono text-[12px] uppercase leading-[1.6] tracking-[0.08em] ${className}`}>{children}</span>
);

// Booked's app window frame (data-testid="app-window"): 12px radius, hairline border, 32px chrome bar with three dots.
// The panel inside is decorative (aria-hidden, no pointer events); the frame carries the label.
const ICONS = [Search, Mail, PhoneCall, BookOpenCheck];

// A clean film frame for the step's motion graphic (no browser chrome: these are explainer scenes, not app screens)
const AppWindow = ({ label, children, placeholder }) => (
  <div className="relative w-full">
    <div role="img" aria-label={label} className="relative overflow-hidden rounded-2xl border border-hairline bg-white shadow-[0_1px_2px_rgba(39,41,45,0.05),0_24px_60px_-32px_rgba(39,41,45,0.35)]">
      <div aria-hidden="true" className="pointer-events-none relative select-none overflow-hidden">
        {children ?? (
          // Neutral stand-in until the product panels are wired up (Booked's panels are ~250-530 px tall at 750 px wide)
          <div className="p-4">
            <div className="flex h-[260px] items-center justify-center rounded-panel border border-dashed border-[rgb(222,226,230)] bg-[rgb(248,248,248)] sm:h-[340px] lg:h-[400px]">
              <Label className="text-[rgb(168,168,174)]">{placeholder}</Label>
            </div>
          </div>
        )}
      </div>
    </div>
  </div>
);

const useIsLg = () => {
  const [lg, setLg] = useState(() => typeof window !== "undefined" && !!window.matchMedia?.(LG).matches);
  useEffect(() => {
    const mq = window.matchMedia?.(LG);
    if (!mq) return undefined;
    const on = () => setLg(mq.matches);
    on();
    mq.addEventListener?.("change", on);
    return () => mq.removeEventListener?.("change", on);
  }, []);
  return lg;
};

// Index of the last step whose top has passed the viewport's centre line (= the step block containing the centre)
const useActiveStep = (refs) => {
  const [active, setActive] = useState(0);
  useEffect(() => {
    let raf = 0;
    const measure = () => {
      raf = 0;
      const mid = window.innerHeight / 2;
      let idx = 0;
      refs.current.forEach((el, i) => {
        if (el && el.getBoundingClientRect().top <= mid) idx = i;
      });
      setActive(idx);
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(measure);
    };
    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [refs]);
  return active;
};

export default function HowItWorks({ visuals }) {
  const s = useStrings({
    en: {
      eyebrow: "How it works",
      title: "From one sentence to a booked meeting",
      step: "Step",
      frame: "Txtit app: {t} screen",
      steps: [
        { t: "Find", d: "One sentence in, real buyers out." },
        { t: "Email", d: "In their language. Sent only when you approve." },
        { t: "Call", d: "In their language. Always says it's an AI." },
        { t: "Learn", d: "Every call leaves a lesson. The next call uses it." },
      ],
    },
    zh: {
      eyebrow: "如何运作",
      title: "从一句话，到约好的会议",
      step: "步骤",
      frame: "Txtit 应用：{t}界面",
      steps: [
        { t: "找客户", d: "一句话进去，真实买家出来。" },
        { t: "发邮件", d: "用对方的语言写，你批准才发出。" },
        { t: "打电话", d: "用对方的语言通话，开口先说明是 AI。" },
        { t: "学经验", d: "每通电话留下经验，下一通直接用上。" },
      ],
    },
  });

  const revealRef = useReveal();
  const stepRefs = useRef([]);
  const active = useActiveStep(stepRefs);
  const isLg = useIsLg();

  const frameLabel = (t) => s.frame.replace("{t}", t);
  const visual = (i) => (Array.isArray(visuals) ? visuals[i] : undefined);

  return (
    <section id="how" ref={revealRef} data-testid="how-it-works" className="scroll-mt-24 bg-fog pt-24 md:pt-32">
      <Container>
        <div className="lp-reveal">
          <p className="text-[18px] font-medium tracking-[-0.01em] text-[rgb(99,109,122)]">{s.eyebrow}</p>
          <h2 className="mt-2 max-w-[640px] text-balance text-[32px] font-medium leading-[1.08] tracking-[-0.03em] text-ink md:text-[48px]">{s.title}</h2>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-10 lg:mt-4 lg:grid-cols-12 lg:gap-12">
          {/* Step texts: 80vh each on lg, centred; the active one is full opacity + medium weight + ink label */}
          <div className="lg:col-span-4">
            {s.steps.map((st, i) => {
              const on = i === active;
              const n = String(i + 1).padStart(2, "0");
              return (
                <div
                  key={n}
                  ref={(el) => { stepRefs.current[i] = el; }}
                  data-i={i}
                  data-testid={`story-step-${n}`}
                  className="py-8 lg:flex lg:min-h-[80vh] lg:flex-col lg:justify-center lg:py-0"
                >
                  <div className={`transition-opacity duration-300 motion-reduce:transition-none ${on ? "opacity-100" : "lg:opacity-[0.55]"}`} aria-current={on ? "step" : undefined}>
                    {(() => {
                      const Icon = ICONS[i];
                      return (
                        <span aria-hidden="true" className={`flex h-16 w-16 items-center justify-center rounded-2xl border transition-colors duration-300 ${on ? "border-ink bg-ink text-white" : "border-hairline bg-white text-ink"}`}>
                          <Icon className="h-8 w-8" strokeWidth={1.5} />
                        </span>
                      );
                    })()}
                    <h3 className={`mt-5 text-balance text-[30px] leading-[1.2] tracking-[-0.03em] text-ink md:text-[40px] ${on ? "font-medium" : "font-normal"}`}>{st.t}</h3>
                    <p className="mt-3 max-w-[320px] text-[17px] leading-relaxed text-body">{st.d}</p>
                  </div>
                  {/* Below lg: each step carries its own app window */}
                  <div className="mt-6 lg:hidden">
                    {!isLg && <AppWindow label={frameLabel(st.t)} placeholder={`${s.step} ${n} · ${st.t}`}>{visual(i)}</AppWindow>}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Sticky stage: only the active panel is mounted; its wrapper fades 0 -> 1 over 500 ms */}
          <div className="hidden lg:col-span-8 lg:block">
            <div className="sticky top-[max(112px,calc(50vh-230px))]" data-testid="story-stage">
              {s.steps.map((st, i) => {
                const on = i === active;
                const n = String(i + 1).padStart(2, "0");
                return (
                  <div
                    key={n}
                    className={`transition-opacity duration-500 ease-out motion-reduce:transition-none ${on ? "relative opacity-100" : "pointer-events-none absolute inset-x-0 top-0 opacity-0"}`}
                  >
                    {isLg && on && <AppWindow label={frameLabel(st.t)} placeholder={`${s.step} ${n} · ${st.t}`}>{visual(i)}</AppWindow>}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </Container>
    </section>
  );
}
