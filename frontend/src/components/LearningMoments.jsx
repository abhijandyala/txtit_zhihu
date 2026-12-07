import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, CheckCircle2, GraduationCap } from "lucide-react";
import { useT } from "../i18n";
import "./landing/landing.css";

// "It learned": a lesson taught in one conversation (or by Chinese exporters on Zhihu) and applied in a later call,
// with both quotes side by side. The lesson is the strong element (charcoal, large); vermilion marks only the
// "applied" evidence.
export default function LearningMoments({ moments, compact = false }) {
  const { t, pick, fmt } = useT();
  if (!moments?.length) return null;
  if (compact) {
    // one line for the Playbook: what it learned, where, and where it was used; the full story is one click away
    const m = moments[0];
    const glow = [m.lesson.id, m.taught.interaction_id].filter(Boolean).join(",");
    return (
      <section className="rounded-panel border border-hairline bg-white/95 px-4 py-3 backdrop-blur" data-testid="learning-moments">
        <p className="text-[13px] text-body">{t("playbook.moments.short")}</p>
        <p className="mt-1 line-clamp-2 text-[15px] font-medium leading-snug text-ink">{pick(m.lesson.text, m.lesson.zh)}</p>
        <p className="mt-1 text-[13px] leading-relaxed text-body">
          {m.taught.source === "zhihu" ? t("playbook.moments.fromZhihu") : t("playbook.moments.taught", { who: m.taught.company || m.taught.contact || "" })}
          {" → "}
          <span className="text-seal-deep">{t("playbook.moments.applied", { who: m.applied.company || m.applied.contact || "" })}</span>
          {" · "}
          <Link to={`/playbook?glow=${glow}`} className="text-ink underline decoration-hairline underline-offset-4 transition-colors hover:decoration-ink" data-testid="moment-glow">
            {t("playbook.moments.story")}
          </Link>
        </p>
      </section>
    );
  }
  const shown = moments;
  return (
    <section className="overflow-hidden rounded-panel border border-hairline bg-white" data-testid="learning-moments">
      <div className="px-6 pt-6 sm:px-8 sm:pt-8">
        <h2 className="text-lg font-medium tracking-[-0.01em] text-body">{t("playbook.moments.title")}</h2>
      </div>
      <div className="divide-y divide-hairline">
        {shown.map((m) => {
          const fromZhihu = m.taught.source === "zhihu";
          const glow = [m.lesson.id, m.taught.interaction_id].filter(Boolean).join(",");
          return (
            <div key={m.lesson.id} className="px-6 py-6 sm:px-8 sm:py-8" data-testid="learning-moment">
              {/* the lesson: the strong element */}
              <p className="text-xl font-medium leading-snug tracking-[-0.015em] text-ink sm:text-2xl">
                {pick(m.lesson.text, m.lesson.zh)}
              </p>

              {/* taught by → applied with */}
              <div className="mt-6 grid items-stretch gap-3 lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] lg:gap-4">
                <div className="min-w-0 rounded-lg border border-hairline p-4 sm:p-5">
                  <p className="break-words text-[13px] leading-relaxed text-body">
                    {fromZhihu ? <BookOpen className="mr-1.5 inline h-3.5 w-3.5 -translate-y-px" strokeWidth={1.75} /> : <GraduationCap className="mr-1.5 inline h-3.5 w-3.5 -translate-y-px" strokeWidth={1.75} />}
                    {fromZhihu ? t("playbook.moments.fromZhihu") : t("playbook.moments.taught", { who: m.taught.company || m.taught.contact || "" })}
                    <span className="block text-slate-400">{fmt.dayTime(m.taught.at)}</span>
                  </p>
                  <p className="mt-3 break-words text-[15px] leading-relaxed text-body" data-testid="moment-taught-quote">
                    {fromZhihu
                      ? m.taught.links?.[0]?.title ? `“${m.taught.links[0].title}”` : m.taught.quote
                      : `“${pick(m.taught.quote_en || m.taught.quote, m.taught.quote_zh) || m.taught.quote}”`}
                  </p>
                  {!fromZhihu && m.taught.quote && m.taught.quote !== pick(m.taught.quote_en || m.taught.quote, m.taught.quote_zh) && (
                    <p className="mt-2 break-words text-[13px] leading-relaxed text-slate-400">{m.taught.quote}</p>
                  )}
                </div>

                <span className="grid h-8 w-8 shrink-0 place-items-center self-center justify-self-center rounded-full border border-hairline bg-white text-body" aria-hidden="true">
                  <ArrowRight className="h-4 w-4 rotate-90 lg:rotate-0" strokeWidth={1.75} />
                </span>

                <div className="min-w-0 rounded-lg border border-hairline p-4 sm:p-5">
                  <p className="break-words text-[13px] leading-relaxed">
                    {/* the evidence that it was used: the one vermilion mark here */}
                    <span className="inline-flex items-center gap-1.5 rounded-md bg-seal-soft px-2 py-0.5 font-medium text-seal-deep">
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-seal" strokeWidth={2} />
                      {t("playbook.moments.applied", { who: m.applied.company || m.applied.contact || "" })}
                    </span>
                    <span className="mt-1 block text-slate-400">{fmt.dayTime(m.applied.at)}</span>
                  </p>
                  <p className="mt-3 break-words text-[15px] leading-relaxed text-ink" data-testid="moment-applied-quote">“{pick(m.applied.quote_en, m.applied.quote_zh)}”</p>
                  {m.applied.quote && m.applied.quote !== m.applied.quote_en && (
                    <p className="mt-2 break-words text-[13px] leading-relaxed text-slate-400">{m.applied.quote}</p>
                  )}
                </div>
              </div>

              <Link to={`/playbook?glow=${glow}`}
                className="mt-5 inline-block text-sm text-ink underline decoration-hairline underline-offset-4 transition-colors hover:decoration-ink" data-testid="moment-glow">
                {t("playbook.moments.show")}
              </Link>
            </div>
          );
        })}
      </div>
    </section>
  );
}
