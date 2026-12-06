import { useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, FlaskConical, Mail, RotateCcw, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { clock } from "../../lib/callFeed";
import { useT } from "../../i18n";

// English / 中文 switch for translations.
export function LangTabs({ lang, setLang }) {
  const { t, lang: appLang } = useT();
  lang = lang || appLang;
  return (
    <div className="flex gap-1 text-xs">
      {[
        ["en", t("common.english")],
        ["zh", t("common.chinese")],
      ].map(([k, label]) => (
        <button key={k} onClick={() => setLang(k)} className={`rounded px-2 py-0.5 ${lang === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
          {label}
        </button>
      ))}
    </div>
  );
}

// Transcript bubbles: what was said, with the English or Chinese translation under it.
export function Transcript({ lines, lang: langProp, agentLabel, themLabel, applied }) {
  const { t, lang: appLang, pick } = useT();
  // line index -> the lessons the agent applied on that line (from the after-call check)
  const appliedAt = {};
  (applied || []).filter((a) => a.applied && a.line != null).forEach((a) => (appliedAt[a.line] = [...(appliedAt[a.line] || []), a]));
  const lang = langProp || appLang;
  agentLabel = agentLabel || t("calls.who.agent");
  themLabel = themLabel || t("calls.who.them");
  return (
    <div className="space-y-2" data-testid="call-transcript">
      {lines.map((l, i) => {
        const tr = lang === "zh" ? l.zh : l.en;
        const used = appliedAt[i];
        const same = tr && tr.trim() === l.text.trim();
        return (
          <div key={`${l.seq ?? l.t}-${l.who}`} className={`flex ${l.who === "agent" ? "" : "justify-end"}`}>
            <div className={`max-w-[82%] rounded-xl px-3 py-2 text-sm ${l.who === "agent" ? "bg-teal-50 text-slate-800" : "bg-slate-900 text-white"} ${used ? "ring-2 ring-violet-300" : ""}`} data-testid={`line-${l.who}`}>
              <p className="mb-0.5 text-[10px] uppercase tracking-wide opacity-60">
                {l.who === "agent" ? agentLabel : themLabel} · {clock(l.t)}
                {l.interrupted && ` · ${t("calls.interrupted")}`}
              </p>
              <p>{l.text}</p>
              {tr && !same && (
                <p className={`mt-1 border-t pt-1 text-xs ${l.who === "agent" ? "border-teal-100 text-slate-500" : "border-slate-700 text-slate-300"}`} data-testid="line-translation">
                  {tr}
                </p>
              )}
              {used && (
                <div className="mt-1.5 space-y-0.5 border-t border-violet-200 pt-1" data-testid="line-applied">
                  {used.map((a) => (
                    <p key={a.id} className="text-[11px] text-violet-700">
                      ✓ {t("calls.appliedLesson")}: {pick(a.title, a.zh)}
                    </p>
                  ))}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

const OUTCOME_KEYS = new Set(["meeting_booked", "samples_requested", "quote_requested", "info_by_email", "follow_up_with_team", "call_back_later", "not_interested", "wrong_person", "no_answer", "other"]);
const TAGS = { Do: "calls.lessonTag.do", Rule: "calls.lessonTag.rule", New: "calls.lessonTag.new", Weaker: "calls.lessonTag.weaker" };

export function LessonList({ lessons, title, empty }) {
  const { t, pick, lang } = useT();
  if (!lessons?.length) return empty ? <p className="text-xs text-slate-400">{empty}</p> : null;
  return (
    <div>
      <div className="mb-1 flex items-center gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</p>
        <Link to={`/playbook?glow=${lessons.map((l) => l.id).join(",")}`} className="text-xs text-teal-700 hover:underline" data-testid="glow-link">
          {t("calls.showInPlaybook")}
        </Link>
      </div>
      <ul className="space-y-1 text-sm text-slate-700">
        {lessons.map((l) => (
          <li key={l.id} className="flex gap-2">
            <span className={`mt-0.5 shrink-0 rounded px-1.5 text-[10px] font-medium ${l.type === "win" ? "bg-teal-100 text-teal-800" : "bg-amber-100 text-amber-800"}`}>
              {l.tagKey ? t(l.tagKey, l.tagVars) : TAGS[l.tag] ? t(TAGS[l.tag]) : l.tag || t(l.type === "win" ? "calls.lessonTag.do" : "calls.lessonTag.rule")}
            </span>
            <span>
              {pick(l.text || l.title, l.zh)}
              {l.source === "practice" && (
                <span className="ml-1 inline-flex items-center gap-0.5 rounded bg-violet-100 px-1 text-[10px] text-violet-700">
                  <FlaskConical className="h-2.5 w-2.5" /> {t("calls.practiceTag")}
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// What came out of a call: outcome, summary, next step, what to confirm, lessons learned, follow-up / meeting.
export function CallSummary({ call: given }) {
  const { t, pick, lang, language } = useT();
  const [fresh, setFresh] = useState(null); // the call after "Try again", until the parent reloads it
  const [retrying, setRetrying] = useState(false);
  const call = fresh && fresh.id === given.id ? fresh : given;
  const retry = async () => {
    setRetrying(true);
    try {
      const { data } = await api.post(`/calls/${call.id}/retry-summary`);
      setFresh(data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setRetrying(false);
    }
  };
  const l = call.learned || {};
  const learned = [
    ...(l.created || []).map((n) => ({ ...n, tagKey: "calls.lessonTag.new" })),
    ...(l.strengthened || []).map((n) => ({ ...n, tagKey: "calls.lessonTag.stronger", tagVars: { n: n.strength } })),
    ...(l.weakened || []).map((n) => ({ ...n, tagKey: "calls.lessonTag.weaker" })),
  ];
  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4" data-testid="call-summary">
      <div className="flex flex-wrap items-center gap-2">
        {call.outcome && (
          <span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs font-medium text-teal-800" data-testid="call-outcome">
            {OUTCOME_KEYS.has(call.outcome) ? t(`calls.outcome.${call.outcome}`) : call.outcome}
          </span>
        )}
        {call.duration_s != null && <span className="text-xs text-slate-500">{t("calls.summary.long", { time: clock(call.duration_s) })}</span>}
        {l.source === "practice" && <span className="text-xs text-violet-700">{t("calls.summary.practiceNote")}</span>}
      </div>
      {call.after_error && (
        <div className="flex flex-wrap items-center gap-2 text-sm text-red-600" data-testid="call-summary-failed">
          <span>{t("calls.summary.failed", { err: call.after_error })}</span>
          <button onClick={retry} disabled={retrying} data-testid="call-summary-retry"
            className="inline-flex items-center gap-1 rounded-md border border-red-200 px-2 py-0.5 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-50">
            <RotateCcw className="h-3 w-3" /> {retrying ? t("calls.summary.retrying") : t("calls.summary.retry")}
          </button>
        </div>
      )}
      {(call.summary || call.summary_zh) && <p className="text-sm text-slate-700">{pick(call.summary, call.summary_zh)}</p>}
      {call.next_step && call.next_step.toLowerCase() !== "none" && (
        <p className="text-sm">
          <span className="font-medium text-slate-900">{t("calls.summary.nextStep")}</span>
          {pick(call.next_step, call.next_step_zh)}
        </p>
      )}
      {call.to_confirm?.length > 0 && (
        <div className="rounded-lg bg-amber-50 p-2 text-sm text-amber-900">
          <span className="font-medium">{t("calls.summary.toConfirm")}</span>
          {(lang === "zh" && call.to_confirm_zh?.length ? call.to_confirm_zh : call.to_confirm).join(lang === "zh" ? "；" : "; ")}
        </div>
      )}
      {(call.applied_lessons || []).length > 0 && (
        <div data-testid="applied-lessons">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
            {t("calls.appliedTitle", { n: call.applied_lessons.filter((a) => a.applied).length, m: call.applied_lessons.length })}
          </p>
          <ul className="space-y-1.5 text-sm">
            {call.applied_lessons.filter((a) => a.applied).map((a) => (
              <li key={a.id} className="text-slate-700">
                <span className="text-violet-700">✓</span> {pick(a.title, a.zh)}
                <span className="block pl-4 text-xs text-slate-500">“{pick(a.quote_en, a.quote_zh) || a.quote}”</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <LessonList lessons={learned} title={t("calls.summary.taught")} empty={call.processed_at ? t("calls.summary.nothingLearned") : null} />
      {call.meeting && (
        <p className="flex items-center gap-1.5 text-sm text-slate-700">
          <CalendarClock className="h-4 w-4 text-teal-700" /> {call.meeting.status === "pending" ? t("calls.summary.meetingPending") : t("calls.summary.meeting", { status: call.meeting.status })}{" "}
          {(lang === "zh" && call.meeting.contact_local_zh) || call.meeting.contact_local} = {(lang === "zh" && call.meeting.owner_local_zh) || call.meeting.owner_local}
        </p>
      )}
      {call.follow_up && (
        <p className="flex items-center gap-1.5 text-sm text-slate-700" data-testid="follow-up-note">
          <Mail className="h-4 w-4 text-teal-700" /> {t("calls.summary.followUp", { lang: language(call.follow_up.language), subject: call.follow_up.subject })}
        </p>
      )}
      {!call.processed_at && (call.status === "completed" || call.status === "failed") && (
        <p className="flex items-center gap-1.5 text-sm text-slate-500">
          <Sparkles className="h-4 w-4 animate-pulse" /> {t("calls.summary.working")}
        </p>
      )}
    </div>
  );
}
