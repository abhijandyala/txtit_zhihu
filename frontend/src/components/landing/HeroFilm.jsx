// The hero carousel: the four motion-graphic scenes (Find, Email, Call, Learn) in one clean frame, with icon tabs.
import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { BookOpenCheck, Mail, PhoneCall, Search } from "lucide-react";
import SceneFind from "./SceneFind";
import SceneEmail from "./SceneEmail";
import SceneCall from "./SceneCall";
import SceneLearn from "./SceneLearn";
import { EASE } from "./scene";
import { useStrings } from "./shared";

const SCENES = [
  { Icon: Search, Comp: SceneFind },
  { Icon: Mail, Comp: SceneEmail },
  { Icon: PhoneCall, Comp: SceneCall },
  { Icon: BookOpenCheck, Comp: SceneLearn },
];

export default function HeroFilm() {
  const s = useStrings({
    en: { tabs: ["Find", "Email", "Call", "Learn"], label: "How Txtit works" },
    zh: { tabs: ["找客户", "发邮件", "打电话", "学经验"], label: "Txtit 如何工作" },
  });
  const [paused, setPaused] = useState(false);
  const [shown, setI] = useState(0);
  useEffect(() => {
    if (paused || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return undefined;
    const id = setInterval(() => setI((k) => (k + 1) % SCENES.length), 10000);
    return () => clearInterval(id);
  }, [paused, shown]);
  const { Comp } = SCENES[shown];

  return (
    <div onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)} data-testid="hero-film" className="mx-auto w-full max-w-[1440px]">
      <div role="tablist" aria-label={s.label} className="mb-5 flex flex-wrap justify-center gap-2">
        {SCENES.map(({ Icon }, n) => {
          const on = n === shown;
          return (
            <button
              key={n}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => setI(n)}
              className={`inline-flex h-10 items-center gap-2 rounded-full px-4 text-[14px] font-medium transition-colors duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-seal ${on ? "bg-white text-ink" : "text-white/60 hover:text-white"}`}
            >
              <Icon className="h-[18px] w-[18px]" strokeWidth={1.6} aria-hidden="true" />
              {s.tabs[n]}
            </button>
          );
        })}
      </div>
      <div className="overflow-hidden rounded-2xl border border-white/10 bg-white shadow-[0_40px_120px_-40px_rgba(0,0,0,0.6)]">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={shown} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.45, ease: EASE }}>
            <Comp active />
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
