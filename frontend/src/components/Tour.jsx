import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { X } from "lucide-react";
import "./landing/landing.css";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useT } from "../i18n";

const DONE = "bridge.tour.done";
export const startTour = () => {
  localStorage.removeItem(DONE);
  window.dispatchEvent(new Event("bridge:tour"));
};

// A 4-step first-visit tour for demo accounts: Today's briefing -> the glowing learning moment -> a contact's
// emails and calls -> "Rehearse with AI buyer". Skippable; remembered once finished or skipped.
export default function Tour() {
  const { user } = useAuth();
  const { t } = useT();
  const navigate = useNavigate();
  const location = useLocation();
  const [step, setStep] = useState(-1);
  const [ids, setIds] = useState(null);
  const [rect, setRect] = useState(null);

  const steps = ids
    ? [
        { path: "/today", target: '[data-testid="briefing"]', title: "tour.1.title", body: "tour.1.body" },
        {
          path: `/playbook?glow=${[ids.lesson, ids.taught].filter(Boolean).join(",")}`,
          match: "/playbook",
          target: '[data-testid="playbook-body"]',
          title: "tour.2.title",
          body: "tour.2.body",
        },
        { path: `/contacts?open=${ids.contact}`, match: "/contacts", target: '[data-testid="contact-panel"]', title: "tour.3.title", body: "tour.3.body" },
        { path: null, match: "/contacts", target: '[data-testid="call-rehearse"]', title: "tour.4.title", body: "tour.4.body" },
      ]
    : [];

  // start on a demo account's first visit (or when asked again from Settings)
  const begin = useCallback(async () => {
    if (!user?.is_demo || localStorage.getItem(DONE)) return;
    try {
      const { data } = await api.get("/playbook/moments", { params: { limit: 1 } });
      const m = data.moments[0];
      if (!m) return;
      setIds({ lesson: m.lesson.id, taught: m.taught.interaction_id, contact: m.applied.contact_id });
      setStep(0);
    } catch {}
  }, [user]);

  useEffect(() => {
    begin();
    window.addEventListener("bridge:tour", begin);
    return () => window.removeEventListener("bridge:tour", begin);
  }, [begin]);

  // go to the step's page
  useEffect(() => {
    const s = steps[step];
    if (!s) return;
    if (s.path && location.pathname + location.search !== s.path) navigate(s.path);
  }, [step]); // eslint-disable-line react-hooks/exhaustive-deps

  // follow the target on screen
  useEffect(() => {
    const s = steps[step];
    if (!s) return setRect(null);
    const tick = () => {
      const el = document.querySelector(s.target);
      if (!el) return setRect(null);
      if (step === 3) el.scrollIntoView({ block: "nearest" });
      const r = el.getBoundingClientRect();
      setRect((old) => (old && old.top === r.top && old.left === r.left && old.width === r.width && old.height === r.height ? old : { top: r.top, left: r.left, width: r.width, height: r.height }));
    };
    tick();
    const timer = setInterval(tick, 250);
    return () => clearInterval(timer);
  }, [step, ids]); // eslint-disable-line react-hooks/exhaustive-deps

  const finish = () => {
    localStorage.setItem(DONE, "1");
    setStep(-1);
  };

  if (step < 0 || !steps[step]) return null;
  const s = steps[step];
  const pad = 6;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  // the card sits next to the target: below it if there's room, else above, else inside at the bottom
  const cardW = Math.min(340, vw - 24);
  let cardTop = vh - 220;
  let cardLeft = Math.max(12, (vw - cardW) / 2);
  if (rect) {
    cardLeft = Math.min(Math.max(12, rect.left), vw - cardW - 12);
    if (rect.width > vw * 0.6 && rect.height > vh * 0.5) {
      // a big area (the playbook web + panel): the card sits at its top-left, over the web
      cardTop = rect.top + 14;
      cardLeft = rect.left + 14;
    } else if (rect.top + rect.height + 200 < vh) cardTop = rect.top + rect.height + 14;
    else if (rect.top > 220) cardTop = rect.top - 200;
    else cardTop = Math.max(12, Math.min(vh - 220, rect.top + rect.height - 210));
  }

  return (
    <div className="fixed inset-0 z-[60]" data-testid="tour">
      {rect ? (
        <div
          className="pointer-events-none fixed rounded-[14px] ring-2 ring-white transition-all duration-300"
          style={{ top: rect.top - pad, left: rect.left - pad, width: rect.width + pad * 2, height: rect.height + pad * 2,
                   boxShadow: "0 0 0 9999px rgba(39,41,45,0.5)" }}
        />
      ) : (
        <div className="fixed inset-0 bg-ink/50" />
      )}
      <div className="fixed rounded-panel border border-hairline bg-white p-5 shadow-[0_12px_40px_rgba(39,41,45,0.16)]" style={{ top: cardTop, left: cardLeft, width: cardW }} data-testid="tour-card">
        <div className="flex items-center gap-2">
          <p className="flex-1 text-[13px] tabular-nums text-body">{t("tour.step", { n: step + 1, m: steps.length })}</p>
          <button onClick={finish} aria-label={t("tour.skip")} className="-mr-1 grid h-7 w-7 place-items-center rounded-md text-body transition-colors hover:bg-fill hover:text-ink">
            <X className="h-4 w-4" strokeWidth={1.75} />
          </button>
        </div>
        <p className="mt-2 text-lg font-medium leading-snug tracking-[-0.01em] text-ink">{t(s.title)}</p>
        <p className="mt-1 text-sm leading-relaxed text-body">{t(s.body)}</p>
        <div className="mt-4 flex items-center gap-2">
          <button onClick={finish} className="text-[13px] text-body underline-offset-4 transition-colors hover:text-ink hover:underline" data-testid="tour-skip">
            {t("tour.skip")}
          </button>
          {step > 0 && (
            <button onClick={() => setStep(step - 1)}
              className="ml-auto inline-flex h-8 items-center rounded-md border border-hairline px-3 text-[13px] text-ink transition-colors hover:bg-paper">
              {t("tour.back")}
            </button>
          )}
          <button
            onClick={() => (step === steps.length - 1 ? finish() : setStep(step + 1))} data-testid="tour-next"
            className={`${step > 0 ? "" : "ml-auto"} inline-flex h-8 items-center rounded-md bg-seal px-3.5 text-[13px] text-white transition-colors hover:bg-seal-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2`}>
            {step === steps.length - 1 ? t("tour.done") : t("tour.next")}
          </button>
        </div>
      </div>
    </div>
  );
}
