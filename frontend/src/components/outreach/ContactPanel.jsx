import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, CalendarCheck, CalendarPlus, ChevronDown, ChevronUp, FlaskConical, Headphones, Loader2, Mail, PenLine, Phone, RefreshCw, Send, Sparkles, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Textarea } from "../ui/textarea";
import DraftEditor, { ModeBadge } from "./DraftEditor";
import LiveCallScreen from "../calls/LiveCallScreen";
import { CallSummary, LangTabs, Transcript } from "../calls/CallParts";
import { CHANNEL_LABEL, OUTCOME_LABEL, clock } from "../../lib/callFeed";
import { api, errMsg } from "../../lib/api";

const INTENT = {
  interested: ["Interested", "bg-teal-100 text-teal-800"],
  wants_call: ["Wants a call", "bg-teal-100 text-teal-800"],
  proposes_time: ["Proposed a time", "bg-teal-100 text-teal-800"],
  question: ["Asked a question", "bg-blue-100 text-blue-800"],
  not_now: ["Not now", "bg-amber-100 text-amber-800"],
  stop: ["Asked to stop", "bg-red-100 text-red-800"],
  out_of_office: ["Out of office", "bg-slate-100 text-slate-600"],
  other: ["Reply", "bg-slate-100 text-slate-600"],
};

function Sent({ m }) {
  const [tab, setTab] = useState("orig");
  const text = tab === "orig" ? m.body : tab === "en" ? m.body_en : m.body_zh;
  return (
    <div className="ml-8 rounded-xl bg-slate-900 p-3 text-sm text-slate-100" data-testid="msg-out">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-400">
        <Send className="h-3 w-3" /> {m.kind === "invite" ? "Invite sent" : "You sent"} · {new Date(m.sent_at || m.created_at).toLocaleString()}
        {m.to_email && m.to_email !== m.real_to_email && <span>(delivered to {m.to_email})</span>}
        <span className="ml-auto flex gap-1">
          {[["orig", m.language || "Original"], ["en", "EN"], ["zh", "中文"]].map(([k, l]) => (
            <button key={k} onClick={() => setTab(k)} className={`rounded px-1.5 ${tab === k ? "bg-white text-slate-900" : "hover:bg-slate-700"}`}>
              {l}
            </button>
          ))}
        </span>
      </div>
      <p className="font-medium">{tab === "en" && m.subject_en ? m.subject_en : tab === "zh" && m.subject_zh ? m.subject_zh : m.subject}</p>
      <p className="mt-1 whitespace-pre-wrap text-slate-200">{text || m.body}</p>
    </div>
  );
}

function Received({ m }) {
  const c = m.classification || {};
  const [label, cls] = INTENT[c.intent] || INTENT.other;
  const learned = c.learned ? [...(c.learned.created || []), ...(c.learned.strengthened || [])] : [];
  return (
    <div className="mr-8 rounded-xl border border-slate-200 bg-white p-3 text-sm" data-testid="msg-in">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <Mail className="h-3 w-3" /> They replied · {new Date(m.sent_at || m.created_at).toLocaleString()}
        {c.intent && <span className={`rounded-full px-2 py-0.5 font-medium ${cls}`} data-testid="intent-chip">{label}</span>}
        {c.mood && <span className="text-slate-400">mood: {c.mood}</span>}
      </div>
      <p className="whitespace-pre-wrap text-slate-800">{m.body}</p>
      {c.summary && (
        <div className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-600">
          <p>{c.summary}</p>
          <p>{c.summary_zh}</p>
          {(c.times || []).filter((t) => t.start_local).map((t) => (
            <p key={t.start_local} className="text-teal-700">
              Proposed: {t.as_written} → {t.start_local.replace("T", " ")} ({t.timezone})
            </p>
          ))}
        </div>
      )}
      {learned.length > 0 && (
        <Link to={`/playbook?glow=${learned.join(",")}`} className="mt-2 inline-flex items-center gap-1 text-xs text-teal-700 hover:underline" data-testid="learned-link">
          <Sparkles className="h-3 w-3" /> Taught the playbook {learned.length} lesson{learned.length > 1 ? "s" : ""}: see them glow →
        </Link>
      )}
      {c.blocked && <p className="mt-2 text-xs text-red-700">Added to do-not-contact. Bridge won't email them again.</p>}
    </div>
  );
}

function MeetingCard({ m, onChanged }) {
  const [busy, setBusy] = useState(false);
  const confirm = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/outreach/meetings/${m.id}/confirm`);
      toast.success(data.invite?.dry_run ? "Dry run: invite recorded, nothing delivered" : "Calendar invite sent");
      onChanged();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className={`rounded-xl border p-3 text-sm ${m.status === "invited" ? "border-teal-300 bg-teal-50" : "border-slate-200 bg-white"}`} data-testid="meeting-card">
      <div className="flex items-center gap-2">
        <CalendarCheck className="h-4 w-4 text-teal-700" />
        <span className="font-medium text-slate-900">{m.title}</span>
        <span className="ml-auto text-xs text-slate-500">{m.status === "invited" ? "Invite sent ✓" : "Not sent yet"}</span>
      </div>
      <p className="mt-1 text-slate-700">
        Their time: <b>{m.contact_local}</b>
      </p>
      <p className="text-slate-700">
        Your time: <b>{m.owner_local}</b> · {m.owner_local_zh}
      </p>
      {m.outside_hours && <p className="mt-1 text-xs text-amber-700">Outside your call hours. Accept it, or offer another time.</p>}
      {m.status === "pending" && (
        <Button size="sm" className="mt-2 bg-slate-900 text-white hover:bg-slate-800" disabled={busy} onClick={confirm} data-testid="send-invite">
          {busy && <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />} Approve & send invite
        </Button>
      )}
    </div>
  );
}

function TimeOptions({ contactId, onBooked }) {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(null);
  useEffect(() => {
    api.get("/outreach/slots", { params: { contact_id: contactId } }).then(({ data }) => setData(data)).catch(() => setData(null));
  }, [contactId]);
  if (!data) return null;
  const book = async (s) => {
    setBusy(s.start_utc);
    try {
      await api.post("/outreach/meetings", { contact_id: contactId, start_utc: s.start_utc, minutes: s.minutes });
      toast.success("Meeting added. Approve the invite to send it.");
      onBooked();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 text-sm" data-testid="time-options">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Times that work for both of you</p>
      <p className="text-xs text-slate-500">
        Their {data.window_contact} ({data.contact_timezone}) × your {data.owner_hours} ({data.owner_timezone})
        {data.lesson_ids.length > 0 && " · follows playbook lessons"}
      </p>
      <ul className="mt-2 space-y-1.5">
        {data.slots.map((s) => (
          <li key={s.start_utc} className="flex items-center gap-2">
            <span className="flex-1">
              {s.contact_local} <span className="text-slate-400">= {s.owner_local_zh}</span>
            </span>
            <Button size="sm" variant="outline" disabled={!!busy} onClick={() => book(s)} data-testid="book-slot">
              {busy === s.start_utc ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CalendarPlus className="h-3.5 w-3.5" />}
            </Button>
          </li>
        ))}
        {data.slots.length === 0 && <li className="text-slate-500">No overlap in the next 7 days. Widen your call hours in Settings.</li>}
      </ul>
    </div>
  );
}

function SimulateReply({ lastSent, onDone }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      await api.post("/outreach/dev/simulate-reply", { message_id: lastSent.id, text });
      setText("");
      onDone();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <details className="rounded-xl border border-violet-200 bg-violet-50/50 p-3 text-sm">
      <summary className="flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-violet-800">
        <FlaskConical className="h-3.5 w-3.5" /> Test tool: pretend they replied
      </summary>
      <Textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder="Me interesa. ¿Podemos hablar el martes a las 11:30?" className="mt-2" data-testid="simulate-text" />
      <Button size="sm" className="mt-2" variant="outline" disabled={busy || !text.trim()} onClick={run} data-testid="simulate-send">
        {busy && <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />} Simulate reply
      </Button>
    </details>
  );
}

// The side panel for one contact: the email thread, drafts to approve, call times and meetings.
// A call in the contact's thread: what kind, when, how it went; open it for the summary and transcript.
function CallCard({ call }) {
  const [open, setOpen] = useState(false);
  const [lang, setLang] = useState("en");
  const Icon = call.channel === "phone" ? Phone : call.channel === "rehearsal" ? Bot : Headphones;
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3" data-testid="call-card">
      <button onClick={() => setOpen(!open)} className="flex w-full items-start gap-2 text-left">
        <Icon className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-slate-900">
            {CHANNEL_LABEL[call.channel]} · {new Date(call.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}
            {call.duration_s != null && ` · ${clock(call.duration_s)}`}
            {call.outcome && <span className="ml-2 rounded-full bg-teal-100 px-2 py-0.5 text-xs font-medium text-teal-800">{OUTCOME_LABEL[call.outcome] || call.outcome}</span>}
          </p>
          <p className="line-clamp-2 text-xs text-slate-500">{call.summary || (call.processed_at ? "" : call.status === "completed" ? "Summarising…" : call.status)}</p>
        </div>
        {open ? <ChevronUp className="h-4 w-4 text-slate-400" /> : <ChevronDown className="h-4 w-4 text-slate-400" />}
      </button>
      {open && (
        <div className="mt-3 space-y-3">
          <div className="flex justify-end">
            <LangTabs lang={lang} setLang={setLang} />
          </div>
          <CallSummary call={call} lang={lang} />
          <Transcript lines={call.transcript || []} lang={lang} themLabel={call.channel === "browser" ? "You" : call.channel === "rehearsal" ? "AI buyer" : "Them"} />
        </div>
      )}
    </div>
  );
}

export default function ContactPanel({ row, onClose, onChanged }) {
  const { c, company, country } = row;
  const [thread, setThread] = useState(null);
  const [meetings, setMeetings] = useState([]);
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(null);
  const [checkedAt, setCheckedAt] = useState(null);
  const [callMode, setCallMode] = useState(null); // browser | phone | rehearsal
  const [calls, setCalls] = useState([]);

  const load = useCallback(async () => {
    const [t, m, s, k] = await Promise.all([
      api.get(`/outreach/threads/${c.id}`),
      api.get("/outreach/meetings", { params: { contact_id: c.id } }),
      api.get("/outreach/status"),
      api.get("/calls", { params: { contact_id: c.id } }),
    ]);
    setThread(t.data.messages);
    setMeetings(m.data.meetings);
    setStatus(s.data);
    setCalls(k.data.calls);
  }, [c.id]);

  useEffect(() => {
    load().catch((e) => toast.error(errMsg(e)));
    const t = setInterval(() => load().catch(() => {}), 30000);
    return () => clearInterval(t);
  }, [load]);

  const refresh = async () => {
    await load();
    onChanged?.();
  };

  const writeFirst = async () => {
    setBusy("draft");
    try {
      await api.post("/outreach/drafts", { contact_id: c.id });
      await refresh();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const checkReplies = async () => {
    setBusy("check");
    try {
      const { data } = await api.post("/outreach/check");
      setCheckedAt(new Date());
      toast.success(data.new.length ? `${data.new.length} new repl${data.new.length > 1 ? "ies" : "y"}` : "No new replies");
      await refresh();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const d = c.data || {};
  const sentFirst = (thread || []).some((m) => m.direction === "out" && m.status === "sent" && !m.in_reply_to);
  const drafts = (thread || []).filter((m) => m.status === "draft" || m.status === "failed");
  const visible = (thread || []).filter((m) => m.status !== "draft" && m.status !== "failed");
  const lastSent = [...visible].reverse().find((m) => m.direction === "out" && m.status === "sent");
  const wantsTimes = (thread || []).some((m) => ["wants_call", "interested", "question", "proposes_time"].includes(m.classification?.intent));

  return (
    <aside className="fixed inset-y-0 right-0 z-40 flex w-full max-w-3xl flex-col border-l border-slate-200 bg-slate-50 shadow-2xl" data-testid="contact-panel">
      <header className="flex items-start gap-3 border-b border-slate-200 bg-white px-5 py-4">
        <div className="min-w-0 flex-1">
          <h2 className="font-display text-xl font-semibold text-slate-900">{c.title}</h2>
          <p className="text-sm text-slate-500">
            {[company?.title, country?.title].filter(Boolean).join(" · ")}
            {d.email && ` · ${d.email}`}
          </p>
          <div className="mt-1">
            <ModeBadge status={status} to={d.email} />
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={checkReplies} disabled={!!busy} data-testid="check-replies">
          {busy === "check" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="mr-1.5 h-3.5 w-3.5" />} Check replies
        </Button>
        <button onClick={onClose} aria-label="Close" className="text-slate-400 hover:text-slate-700">
          <X className="h-5 w-5" />
        </button>
      </header>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-white px-5 py-2" data-testid="call-buttons">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Call</span>
        <Button variant="outline" size="sm" onClick={() => setCallMode("browser")} title="Practice: you play the buyer; the agent calls as it would for real" data-testid="call-browser">
          <Headphones className="mr-1.5 h-3.5 w-3.5" /> Call in browser
        </Button>
        <Button variant="outline" size="sm" onClick={() => setCallMode("phone")} title={status?.test_mode ? "Test mode: rings your own phone (CALL_TEST_TO), not theirs" : "Calls their phone (only once they agreed to a call)"} data-testid="call-phone">
          <Phone className="mr-1.5 h-3.5 w-3.5" /> {status?.test_mode ? "Call my phone (test)" : "Call their phone"}
        </Button>
        <Button variant="outline" size="sm" onClick={() => setCallMode("rehearsal")} title="The agent calls an AI buyer for this country; lessons are marked practice" data-testid="call-rehearse">
          <Bot className="mr-1.5 h-3.5 w-3.5" /> Rehearse with AI buyer
        </Button>
      </div>
      {checkedAt && <p className="bg-white px-5 pb-2 text-xs text-slate-400">Last checked {checkedAt.toLocaleTimeString()} · also checks every 30 seconds</p>}

      <div className="flex-1 space-y-3 overflow-y-auto p-5">
        {thread === null && <Loader2 className="mx-auto h-5 w-5 animate-spin text-slate-400" />}
        {thread && visible.length === 0 && drafts.length === 0 && calls.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center">
            <p className="text-sm text-slate-600">No emails yet. Bridge writes the first one in their language, using what Discovery found and your playbook.</p>
            <Button className="mt-3 bg-slate-900 text-white hover:bg-slate-800" onClick={writeFirst} disabled={!!busy} data-testid="write-first">
              {busy === "draft" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <PenLine className="mr-2 h-4 w-4" />} Write first email
            </Button>
          </div>
        )}
        {[...visible.map((m) => ({ at: m.sent_at || m.created_at, m })), ...calls.map((k) => ({ at: k.created_at, k }))]
          .sort((a, b) => Date.parse(a.at) - Date.parse(b.at))
          .map(({ m, k }) => (k ? <CallCard key={k.id} call={k} /> : m.direction === "out" ? <Sent key={m.id} m={m} /> : <Received key={m.id} m={m} />))}
        {meetings.map((m) => (
          <MeetingCard key={m.id} m={m} onChanged={refresh} />
        ))}
        {drafts.filter((m) => m.kind !== "invite").map((m) => (
          <DraftEditor key={m.id} message={m} status={status} onChanged={refresh} />
        ))}
        {wantsTimes && <TimeOptions contactId={c.id} onBooked={refresh} />}
        {status?.test_mode && lastSent && <SimulateReply lastSent={lastSent} onDone={refresh} />}
        {sentFirst && drafts.length === 0 && !wantsTimes && visible[visible.length - 1]?.direction === "out" && (
          <p className="text-center text-xs text-slate-400">Waiting for their reply.</p>
        )}
      </div>
      {callMode && (
        <LiveCallScreen contact={c} mode={callMode} testMode={status?.test_mode} onClose={() => setCallMode(null)} onEnded={refresh} />
      )}
    </aside>
  );
}
