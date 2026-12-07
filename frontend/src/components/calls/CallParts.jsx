import { useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, FlaskConical, Mail, RotateCcw, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { clock } from "../../lib/callFeed";
import { useT } from "../../i18n";
import "../landing/landing.css";

// Booked-style building blocks shared by the Calls page, the live call screen and the contact panel.
// Section heading inside a call summary: sentence case, not a mono eyebrow.
const EYEBROW = "text-sm font-medium text-ink";
const TAG = "lp-mono inline-flex h-5 min-w-[2.5rem] shrink-0 items-center justify-center whitespace-nowrap rounded border px-1.5 text-[10px] uppercase leading-none tracking-[0.06em]";

// English / 中文 switch for translations (Booked's segmented control).
export function LangTabs({ lang, setLang }) {
  const { t, lang: appLang } = useT();
  lang = lang || appLang;
  return (
    <div className="flex rounded-lg border border-hairline bg-white p-0.5 text-xs">
      {[
        ["en", t("common.english")],
        ["zh", t("common.chinese")],
      ].map(([k, label]) => (
        <button key={k} onClick={() => setLang(k)} className={`h-7 rounded-md px-2.5 transition-colors ${lang === k ? "bg-ink text-white" : "text-body hover:text-ink"}`}>
          {label}
        </button>
      ))}
    </div>
  );
}

// Transcript as Booked's chat bubbles: the agent in ink on the right, the other side in white on the left,
// with the English or Chinese translation in grey under each line.
export function Transcript({ lines, lang: langProp, agentLabel, themLabel, applied }) {
  const { t, lang: appLang, pick } = useT();
  // line index -> the lessons the agent applied on that line (from the after-call check)
  const appliedAt = {};
  (applied || []).filter((a) => a.applied && a.line != null).forEach((a) => (appliedAt[a.line] = [...(appliedAt[a.line] || []), a]));
  const lang = langProp || appLang;
  agentLabel = agentLabel || t("calls.who.agent");
  themLabel = themLabel || t("calls.who.them");
  return (
    <div className="flex flex-col gap-3" data-testid="call-transcript">
      {lines.map((l, i) => {
        const tr = lang === "zh" ? l.zh : l.en;
        const used = appliedAt[i];
        const same = tr && tr.trim() === l.text.trim();
        const agent = l.who === "agent";
        return (
          <div key={`${l.seq ?? l.t}-${l.who}`} className={`flex ${agent ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[88%] break-words rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed sm:max-w-[78%] ${agent ? "bg-ink text-white" : "border border-hairline bg-white text-ink"} ${used ? "ring-2 ring-seal/50" : ""}`}
              data-testid={`line-${l.who}`}
            >
              <p className={`lp-mono mb-1 text-[11px] uppercase tracking-[0.06em] ${agent ? "text-white/55" : "text-slate-500"}`}>
                {agent ? agentLabel : themLabel} · {clock(l.t)}
                {l.interrupted && ` · ${t("calls.interrupted")}`}
              </p>
              <p>{l.text}</p>
              {tr && !same && (
                <p className={`mt-2 border-t pt-2 text-[13px] leading-relaxed ${agent ? "border-white/15 text-white/60" : "border-hairline text-slate-500"}`} data-testid="line-translation">
                  {tr}
                </p>
              )}
              {used && (
                <div className={`mt-2 space-y-0.5 border-t pt-2 ${agent ? "border-white/15" : "border-hairline"}`} data-testid="line-applied">
                  {used.map((a) => (
                    <p key={a.id} className={`text-[12px] leading-snug ${agent ? "text-seal" : "text-seal-deep"}`}>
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

// Small mono tag: "New" is solid ink, a rule sits on the grey fill, everything else is a hairline outline.
function tagTone(l) {
  if (l.tagKey === "calls.lessonTag.new" || l.tag === "New") return "border-ink bg-ink text-white";
  if (l.tagKey === "calls.lessonTag.weaker" || l.tag === "Weaker") return "border-hairline bg-white text-slate-400";
  if (!l.tagKey && !l.tag && l.type !== "win") return "border-transparent bg-fill text-body";
  if (l.tag === "Rule") return "border-transparent bg-fill text-body";
  return "border-hairline bg-white text-ink";
}

// The outcome as a Booked status chip: a booked meeting is the one result that gets the ink fill.
export function OutcomeChip({ outcome, testid }) {
  const { t } = useT();
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-md px-2 py-0.5 text-xs ${outcome === "meeting_booked" ? "bg-ink text-white" : "bg-fill text-ink"}`}
      data-testid={testid}
    >
      {OUTCOME_KEYS.has(outcome) ? t(`calls.outcome.${outcome}`) : outcome}
    </span>
  );
}

export function LessonList({ lessons, title, empty }) {
  const { t, pick } = useT();
  if (!lessons?.length) return empty ? <p className="text-sm text-slate-500">{empty}</p> : null;
  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        {title ? <p className={EYEBROW}>{title}</p> : <span />}
        <Link
          to={`/playbook?glow=${lessons.map((l) => l.id).join(",")}`}
          className="text-[13px] text-ink underline decoration-slate-300 underline-offset-4 transition-colors hover:decoration-ink"
          data-testid="glow-link"
        >
          {t("calls.showInPlaybook")}
        </Link>
      </div>
      <ul className="mt-2 divide-y divide-hairline">
        {lessons.map((l) => (
          <li key={l.id} className="flex items-start gap-3 py-2.5 last:pb-0">
            <span className={`${TAG} mt-[2px] ${tagTone(l)}`}>
              {l.tagKey ? t(l.tagKey, l.tagVars) : TAGS[l.tag] ? t(TAGS[l.tag]) : l.tag || t(l.type === "win" ? "calls.lessonTag.do" : "calls.lessonTag.rule")}
            </span>
            <span className="min-w-0 text-[14px] leading-relaxed text-ink">
              {pick(l.text || l.title, l.zh)}
              {l.source === "practice" && (
                <span className={`${TAG} ml-2 min-w-0 gap-1 border-hairline bg-white align-[1px] text-slate-500`}>
                  <FlaskConical className="h-2.5 w-2.5" strokeWidth={1.75} /> {t("calls.practiceTag")}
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
  const applied = (call.applied_lessons || []).filter((a) => a.applied);
  const confirm = lang === "zh" && call.to_confirm_zh?.length ? call.to_confirm_zh : call.to_confirm || [];
  return (
    <section className="space-y-5 rounded-panel border border-hairline bg-white p-5 sm:p-6" data-testid="call-summary">
      {(call.outcome || call.duration_s != null || l.source === "practice") && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          {call.outcome && <OutcomeChip outcome={call.outcome} testid="call-outcome" />}
          {call.duration_s != null && <span className="text-sm tabular-nums text-body">{t("calls.summary.long", { time: clock(call.duration_s) })}</span>}
          {l.source === "practice" && (
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
              <FlaskConical className="h-3.5 w-3.5" strokeWidth={1.75} /> {t("calls.summary.practiceNote")}
            </span>
          )}
        </div>
      )}
      {call.after_error && (
        <div className="flex flex-wrap items-center gap-2 text-sm text-red-700" data-testid="call-summary-failed">
          <span>{t("calls.summary.failed", { err: call.after_error })}</span>
          <button
            onClick={retry}
            disabled={retrying}
            data-testid="call-summary-retry"
            className="inline-flex h-7 items-center gap-1.5 rounded-md border border-hairline bg-white px-2.5 text-xs text-ink transition-colors hover:bg-paper disabled:opacity-50"
          >
            <RotateCcw className="h-3 w-3" strokeWidth={1.75} /> {retrying ? t("calls.summary.retrying") : t("calls.summary.retry")}
          </button>
        </div>
      )}
      {(call.summary || call.summary_zh) && <p className="text-[15px] leading-relaxed text-ink">{pick(call.summary, call.summary_zh)}</p>}
      {call.next_step && call.next_step.toLowerCase() !== "none" && (
        <p className="text-[15px] leading-relaxed text-body">
          <span className="font-medium text-ink">{t("calls.summary.nextStep")}</span>
          {pick(call.next_step, call.next_step_zh)}
        </p>
      )}
      {confirm.length > 0 && (
        <div className="rounded-lg border border-hairline bg-paper px-4 py-3">
          <p className="text-sm font-medium text-ink">{t("calls.summary.toConfirm")}</p>
          <ul className="mt-1.5 space-y-1 text-sm leading-relaxed text-body">
            {confirm.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
        </div>
      )}
      {(call.applied_lessons || []).length > 0 && (
        <div className="border-t border-hairline pt-5" data-testid="applied-lessons">
          <p className={EYEBROW}>{t("calls.appliedTitle", { n: applied.length, m: call.applied_lessons.length })}</p>
          {applied.length > 0 && (
            <ul className="mt-3 space-y-3">
              {applied.map((a) => (
                <li key={a.id} className="flex gap-2.5">
                  <span className="shrink-0 text-[14px] font-medium leading-relaxed text-seal-deep" aria-hidden="true">✓</span>
                  <div className="min-w-0">
                    <p className="text-[14px] leading-relaxed text-ink">{pick(a.title, a.zh)}</p>
                    <p className="mt-1 text-[13px] leading-relaxed text-body">“{pick(a.quote_en, a.quote_zh) || a.quote}”</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      {(learned.length > 0 || call.processed_at) && (
        <div className="border-t border-hairline pt-5">
          {learned.length > 0 ? (
            <LessonList lessons={learned} title={t("calls.summary.taught")} />
          ) : (
            <>
              <p className={EYEBROW}>{t("calls.summary.taught")}</p>
              <p className="mt-2 text-sm text-slate-500">{t("calls.summary.nothingLearned")}</p>
            </>
          )}
        </div>
      )}
      {(call.meeting || call.follow_up) && (
        <div className="space-y-2.5 border-t border-hairline pt-5">
          {call.meeting && (
            <p className="flex items-start gap-2.5 text-sm leading-relaxed text-ink">
              <CalendarClock strokeWidth={1.75} className="mt-0.5 h-4 w-4 shrink-0 text-body" />
              <span>
                {call.meeting.status === "pending" ? t("calls.summary.meetingPending") : t("calls.summary.meeting", { status: call.meeting.status })}{" "}
                {(lang === "zh" && call.meeting.contact_local_zh) || call.meeting.contact_local} = {(lang === "zh" && call.meeting.owner_local_zh) || call.meeting.owner_local}
              </span>
            </p>
          )}
          {call.follow_up && (
            <p className="flex items-start gap-2.5 text-sm leading-relaxed text-ink" data-testid="follow-up-note">
              <Mail strokeWidth={1.75} className="mt-0.5 h-4 w-4 shrink-0 text-body" />
              <span>{t("calls.summary.followUp", { lang: language(call.follow_up.language), subject: call.follow_up.subject })}</span>
            </p>
          )}
        </div>
      )}
      {!call.processed_at && (call.status === "completed" || call.status === "failed") && (
        <p className="flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.75} /> {t("calls.summary.working")}
        </p>
      )}
    </section>
  );
}
