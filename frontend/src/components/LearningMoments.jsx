import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, CheckCircle2, GraduationCap, Sparkles } from "lucide-react";
import { useT } from "../i18n";

// "It learned": a lesson taught in one conversation (or by Chinese exporters on Zhihu) and applied in a later call,
// with both quotes side by side.
export default function LearningMoments({ moments, compact = false }) {
  const { t, pick, fmt } = useT();
  if (!moments?.length) return null;
  if (compact) {
    // one line for the Playbook: what it learned, where, and where it was used; the full story is one click away
    const m = moments[0];
    const glow = [m.lesson.id, m.taught.interaction_id].filter(Boolean).join(",");
    return (
      <section className="rounded-xl border border-violet-200 bg-white/95 px-4 py-3 backdrop-blur" data-testid="learning-moments">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-violet-700">
          <Sparkles className="h-3.5 w-3.5" /> {t("playbook.moments.short")}
        </p>
        <p className="mt-1 line-clamp-2 text-sm font-medium text-slate-900">{pick(m.lesson.text, m.lesson.zh)}</p>
        <p className="mt-1 text-xs text-slate-500">
          {m.taught.source === "zhihu" ? t("playbook.moments.fromZhihu") : t("playbook.moments.taught", { who: m.taught.company || m.taught.contact || "" })}
          {" → "}
          {t("playbook.moments.applied", { who: m.applied.company || m.applied.contact || "" })}
          {" · "}
          <Link to={`/playbook?glow=${glow}`} className="text-teal-700 hover:underline" data-testid="moment-glow">
            {t("playbook.moments.story")}
          </Link>
        </p>
      </section>
    );
  }
  const shown = moments;
  return (
    <section className="rounded-2xl border border-violet-200 bg-gradient-to-br from-violet-50 to-white p-5" data-testid="learning-moments">
      <h2 className="mb-3 flex items-center gap-2 font-display text-base font-semibold text-slate-900">
        <Sparkles className="h-4 w-4 text-violet-600" /> {t("playbook.moments.title")}
      </h2>
      <div className="space-y-4">
        {shown.map((m) => {
          const fromZhihu = m.taught.source === "zhihu";
          const glow = [m.lesson.id, m.taught.interaction_id].filter(Boolean).join(",");
          return (
            <div key={m.lesson.id} data-testid="learning-moment">
              <p className="text-sm font-medium text-slate-900">{pick(m.lesson.text, m.lesson.zh)}</p>
              <div className="mt-2 grid items-stretch gap-2 md:grid-cols-[1fr_auto_1fr]">
                <div className="rounded-lg border border-slate-200 bg-white p-3">
                  <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {fromZhihu ? <BookOpen className="h-3.5 w-3.5 text-sky-600" /> : <GraduationCap className="h-3.5 w-3.5 text-violet-600" />}
                    {fromZhihu ? t("playbook.moments.fromZhihu") : t("playbook.moments.taught", { who: m.taught.company || m.taught.contact || "" })}
                    <span className="font-normal normal-case text-slate-400">· {fmt.dayTime(m.taught.at)}</span>
                  </p>
                  <p className="text-sm text-slate-600" data-testid="moment-taught-quote">
                    {fromZhihu
                      ? m.taught.links?.[0]?.title ? `“${m.taught.links[0].title}”` : m.taught.quote
                      : `“${pick(m.taught.quote_en || m.taught.quote, m.taught.quote_zh) || m.taught.quote}”`}
                  </p>
                  {!fromZhihu && m.taught.quote && m.taught.quote !== pick(m.taught.quote_en || m.taught.quote, m.taught.quote_zh) && (
                    <p className="mt-1 text-xs text-slate-400">{m.taught.quote}</p>
                  )}
                </div>
                <ArrowRight className="hidden h-5 w-5 self-center text-violet-400 md:block" />
                <div className="rounded-lg border border-teal-200 bg-white p-3">
                  <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-teal-700">
                    <CheckCircle2 className="h-3.5 w-3.5" /> {t("playbook.moments.applied", { who: m.applied.company || m.applied.contact || "" })}
                    <span className="font-normal normal-case text-slate-400">· {fmt.dayTime(m.applied.at)}</span>
                  </p>
                  <p className="text-sm text-slate-800" data-testid="moment-applied-quote">“{pick(m.applied.quote_en, m.applied.quote_zh)}”</p>
                  {m.applied.quote && m.applied.quote !== m.applied.quote_en && (
                    <p className="mt-1 text-xs text-slate-400">{m.applied.quote}</p>
                  )}
                </div>
              </div>
              <Link to={`/playbook?glow=${glow}`} className="mt-2 inline-block text-xs text-teal-700 hover:underline" data-testid="moment-glow">
                {t("playbook.moments.show")}
              </Link>
            </div>
          );
        })}
      </div>
    </section>
  );
}
