import { Link } from "react-router-dom";
import { CalendarClock, FlaskConical, Mail, Sparkles } from "lucide-react";
import { OUTCOME_LABEL, clock } from "../../lib/callFeed";

// English / 中文 switch for translations.
export function LangTabs({ lang, setLang }) {
  return (
    <div className="flex gap-1 text-xs">
      {[
        ["en", "English"],
        ["zh", "中文"],
      ].map(([k, label]) => (
        <button key={k} onClick={() => setLang(k)} className={`rounded px-2 py-0.5 ${lang === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
          {label}
        </button>
      ))}
    </div>
  );
}

// Transcript bubbles: what was said, with the English or Chinese translation under it.
export function Transcript({ lines, lang, agentLabel = "Bridge", themLabel = "Them" }) {
  return (
    <div className="space-y-2" data-testid="call-transcript">
      {lines.map((l) => {
        const tr = lang === "zh" ? l.zh : l.en;
        const same = tr && tr.trim() === l.text.trim();
        return (
          <div key={`${l.seq ?? l.t}-${l.who}`} className={`flex ${l.who === "agent" ? "" : "justify-end"}`}>
            <div className={`max-w-[82%] rounded-xl px-3 py-2 text-sm ${l.who === "agent" ? "bg-teal-50 text-slate-800" : "bg-slate-900 text-white"}`} data-testid={`line-${l.who}`}>
              <p className="mb-0.5 text-[10px] uppercase tracking-wide opacity-60">
                {l.who === "agent" ? agentLabel : themLabel} · {clock(l.t)}
                {l.interrupted && " · interrupted"}
              </p>
              <p>{l.text}</p>
              {tr && !same && (
                <p className={`mt-1 border-t pt-1 text-xs ${l.who === "agent" ? "border-teal-100 text-slate-500" : "border-slate-700 text-slate-300"}`} data-testid="line-translation">
                  {tr}
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function LessonList({ lessons, title, empty }) {
  if (!lessons?.length) return empty ? <p className="text-xs text-slate-400">{empty}</p> : null;
  return (
    <div>
      <div className="mb-1 flex items-center gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</p>
        <Link to={`/playbook?glow=${lessons.map((l) => l.id).join(",")}`} className="text-xs text-teal-700 hover:underline" data-testid="glow-link">
          Show in Playbook →
        </Link>
      </div>
      <ul className="space-y-1 text-sm text-slate-700">
        {lessons.map((l) => (
          <li key={l.id} className="flex gap-2">
            <span className={`mt-0.5 shrink-0 rounded px-1.5 text-[10px] font-medium ${l.type === "win" ? "bg-teal-100 text-teal-800" : "bg-amber-100 text-amber-800"}`}>
              {l.tag || (l.type === "win" ? "Do" : "Rule")}
            </span>
            <span>
              {l.text || l.title}
              {l.source === "practice" && (
                <span className="ml-1 inline-flex items-center gap-0.5 rounded bg-violet-100 px-1 text-[10px] text-violet-700">
                  <FlaskConical className="h-2.5 w-2.5" /> practice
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
export function CallSummary({ call, lang }) {
  const l = call.learned || {};
  const learned = [
    ...(l.created || []).map((n) => ({ ...n, tag: "New" })),
    ...(l.strengthened || []).map((n) => ({ ...n, tag: `Stronger (${n.strength})` })),
    ...(l.weakened || []).map((n) => ({ ...n, tag: "Weaker" })),
  ];
  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4" data-testid="call-summary">
      <div className="flex flex-wrap items-center gap-2">
        {call.outcome && (
          <span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs font-medium text-teal-800" data-testid="call-outcome">
            {OUTCOME_LABEL[call.outcome] || call.outcome}
          </span>
        )}
        {call.duration_s != null && <span className="text-xs text-slate-500">{clock(call.duration_s)} long</span>}
        {l.source === "practice" && <span className="text-xs text-violet-700">Practice: lessons are kept apart from real ones</span>}
      </div>
      {call.after_error && <p className="text-sm text-red-600">Summary failed: {call.after_error}</p>}
      {(call.summary || call.summary_zh) && <p className="text-sm text-slate-700">{lang === "zh" ? call.summary_zh || call.summary : call.summary}</p>}
      {call.next_step && call.next_step.toLowerCase() !== "none" && (
        <p className="text-sm">
          <span className="font-medium text-slate-900">Next step: </span>
          {lang === "zh" ? call.next_step_zh || call.next_step : call.next_step}
        </p>
      )}
      {call.to_confirm?.length > 0 && (
        <div className="rounded-lg bg-amber-50 p-2 text-sm text-amber-900">
          <span className="font-medium">You need to confirm: </span>
          {call.to_confirm.join("; ")}
        </div>
      )}
      <LessonList lessons={learned} title="What it taught the playbook" empty={call.processed_at ? "Nothing new learned." : null} />
      {call.meeting && (
        <p className="flex items-center gap-1.5 text-sm text-slate-700">
          <CalendarClock className="h-4 w-4 text-teal-700" /> Meeting {call.meeting.status === "pending" ? "booked, invite waiting for your approval" : call.meeting.status}:{" "}
          {call.meeting.contact_local} = {call.meeting.owner_local}
        </p>
      )}
      {call.follow_up && (
        <p className="flex items-center gap-1.5 text-sm text-slate-700" data-testid="follow-up-note">
          <Mail className="h-4 w-4 text-teal-700" /> Follow-up email drafted ({call.follow_up.language}): “{call.follow_up.subject}”, waiting for your approval in the contact's thread.
        </p>
      )}
      {!call.processed_at && (call.status === "completed" || call.status === "failed") && (
        <p className="flex items-center gap-1.5 text-sm text-slate-500">
          <Sparkles className="h-4 w-4 animate-pulse" /> Summarising and learning from the call…
        </p>
      )}
    </div>
  );
}
