import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Ban, Bot, CalendarCheck, CalendarPlus, ChevronDown, ChevronUp, FlaskConical, Headphones, Loader2, Mail, PenLine, Phone, RefreshCw, Send, Sparkles, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Textarea } from "../ui/textarea";
import DraftEditor, { ModeBadge } from "./DraftEditor";
import LiveCallScreen from "../calls/LiveCallScreen";
import { CallSummary, LangTabs, Transcript } from "../calls/CallParts";
import { clock } from "../../lib/callFeed";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { useAuth } from "../../context/AuthContext";

const INTENT = {
  interested: "bg-teal-100 text-teal-800",
  wants_call: "bg-teal-100 text-teal-800",
  proposes_time: "bg-teal-100 text-teal-800",
  question: "bg-blue-100 text-blue-800",
  not_now: "bg-amber-100 text-amber-800",
  stop: "bg-red-100 text-red-800",
  out_of_office: "bg-slate-100 text-slate-600",
  other: "bg-slate-100 text-slate-600",
};

function Sent({ m }) {
  const { t, fmt, lang, pick, language, mood, zone, country: countryName } = useT();
  const [tab, setTab] = useState("orig");
  const text = tab === "orig" ? m.body : tab === "en" ? m.body_en : m.body_zh;
  return (
    <div className="ml-8 rounded-xl bg-slate-900 p-3 text-sm text-slate-100" data-testid="msg-out">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-400">
        <Send className="h-3 w-3" /> {m.kind === "invite" ? t("contacts.sent.invite") : t("contacts.sent.you")} · {fmt.dayTime(m.sent_at || m.created_at)}
        {m.to_email && m.to_email !== m.real_to_email && <span>{t("contacts.deliveredTo", { email: m.to_email })}</span>}
        <span className="ml-auto flex gap-1">
          {[["orig", language(m.language) || t("contacts.original")], ["en", "EN"], ["zh", "中文"]].map(([k, l]) => (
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
  const { t, fmt, pick, lang, language, mood, zone, country: countryName } = useT();
  const c = m.classification || {};
  const intent = INTENT[c.intent] ? c.intent : "other";
  const label = t(`contacts.intent.${intent}`);
  const cls = INTENT[intent];
  const learned = c.learned ? [...(c.learned.created || []), ...(c.learned.strengthened || [])] : [];
  return (
    <div className="mr-8 rounded-xl border border-slate-200 bg-white p-3 text-sm" data-testid="msg-in">
      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <Mail className="h-3 w-3" /> {t("contacts.theyReplied")} · {fmt.dayTime(m.sent_at || m.created_at)}
        {c.intent && <span className={`rounded-full px-2 py-0.5 font-medium ${cls}`} data-testid="intent-chip">{label}</span>}
        {c.mood && <span className="text-slate-400">{t("contacts.mood", { mood: mood(c.mood) })}</span>}
      </div>
      <p className="whitespace-pre-wrap text-slate-800">{m.body}</p>
      {c.summary && (
        <div className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-600">
          <p>{pick(c.summary, c.summary_zh)}</p>
          {(c.times || []).filter((x) => x.start_local).map((x) => (
            <p key={x.start_local} className="text-teal-700">
              {t("contacts.proposed", { text: x.as_written, start: x.start_local.replace("T", " "), tz: zone(x.timezone) })}
            </p>
          ))}
        </div>
      )}
      {learned.length > 0 && (
        <Link to={`/playbook?glow=${learned.join(",")}`} className="mt-2 inline-flex items-center gap-1 text-xs text-teal-700 hover:underline" data-testid="learned-link">
          <Sparkles className="h-3 w-3" /> {learned.length > 1 ? t("contacts.taughtMany", { n: learned.length }) : t("contacts.taughtOne")}
        </Link>
      )}
      {c.blocked && <p className="mt-2 text-xs text-red-700">{t("contacts.blocked")}</p>}
    </div>
  );
}

function MeetingCard({ m, onChanged }) {
  const { t, lang, pick, language, mood, zone, country: countryName } = useT();
  const [busy, setBusy] = useState(false);
  const confirm = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/outreach/meetings/${m.id}/confirm`);
      toast.success(data.invite?.dry_run ? t("contacts.meeting.dryRun") : t("contacts.meeting.sent"));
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
        <span className="ml-auto text-xs text-slate-500">{m.status === "invited" ? t("contacts.meeting.inviteSent") : t("contacts.meeting.notSent")}</span>
      </div>
      <p className="mt-1 text-slate-700">
        {t("contacts.meeting.theirTime")} <b>{(lang === "zh" && m.contact_local_zh) || m.contact_local}</b>
      </p>
      <p className="text-slate-700">
        {t("contacts.meeting.yourTime")} <b>{lang === "zh" && m.owner_local_zh ? m.owner_local_zh : m.owner_local}</b>
      </p>
      {m.outside_hours && <p className="mt-1 text-xs text-amber-700">{t("contacts.meeting.outside")}</p>}
      {m.status === "pending" && (
        <Button size="sm" className="mt-2 bg-slate-900 text-white hover:bg-slate-800" disabled={busy} onClick={confirm} data-testid="send-invite">
          {busy && <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />} {t("contacts.meeting.approve")}
        </Button>
      )}
    </div>
  );
}

function TimeOptions({ contactId, onBooked }) {
  const { t, pick, lang, language, mood, zone, country: countryName } = useT();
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
      toast.success(t("contacts.slots.booked"));
      onBooked();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 text-sm" data-testid="time-options">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{t("contacts.slots.title")}</p>
      <p className="text-xs text-slate-500">
        {t("contacts.slots.window", { theirs: data.window_contact, tz: zone(data.contact_timezone), yours: data.owner_hours, ownerTz: zone(data.owner_timezone) })}
        {data.lesson_ids.length > 0 && t("contacts.slots.followsLessons")}
      </p>
      {data.note && <p className="mt-1 text-xs text-amber-700" data-testid="slots-note">{pick(data.note, data.note_zh)}</p>}
      <ul className="mt-2 space-y-1.5">
        {data.slots.map((s) => (
          <li key={s.start_utc} className="flex items-center gap-2">
            <span className="flex-1">
              {(lang === "zh" && s.contact_local_zh) || s.contact_local} <span className="text-slate-400">= {pick(s.owner_local, s.owner_local_zh)}</span>
              {s.outside_for && (
                <span className="ml-2 rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-700" data-testid="slot-outside">
                  {t(`contacts.slots.outside.${s.outside_for}`)}
                </span>
              )}
            </span>
            <Button size="sm" variant="outline" disabled={!!busy} onClick={() => book(s)} title={t("contacts.slots.book")} aria-label={t("contacts.slots.book")} data-testid="book-slot">
              {busy === s.start_utc ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CalendarPlus className="h-3.5 w-3.5" />}
            </Button>
          </li>
        ))}
        {data.slots.length === 0 && <li className="text-slate-500">{t("contacts.slots.none")}</li>}
      </ul>
    </div>
  );
}

function SimulateReply({ lastSent, onDone }) {
  const { t, lang, pick, language, mood, zone, country: countryName } = useT();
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
        <FlaskConical className="h-3.5 w-3.5" /> {t("contacts.sim.title")}
      </summary>
      <Textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder={t("contacts.sim.placeholder")} className="mt-2" data-testid="simulate-text" />
      <Button size="sm" className="mt-2" variant="outline" disabled={busy || !text.trim()} onClick={run} data-testid="simulate-send" aria-label={t("contacts.sim.send")} title={t("contacts.sim.send")}>
        {busy && <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />} {t("contacts.sim.run")}
      </Button>
    </details>
  );
}

// The side panel for one contact: the email thread, drafts to approve, call times and meetings.
// A call in the contact's thread: what kind, when, how it went; open it for the summary and transcript.
function CallCard({ call }) {
  const { t, lang: appLang, fmt, pick, language, mood, zone, country: countryName } = useT();
  const [open, setOpen] = useState(false);
  const [lang, setLang] = useState(appLang);
  const Icon = call.channel === "phone" ? Phone : call.channel === "rehearsal" ? Bot : Headphones;
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3" data-testid="call-card">
      <button onClick={() => setOpen(!open)} className="flex w-full items-start gap-2 text-left">
        <Icon className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-slate-900">
            {t(`calls.channel.${call.channel}`)} · {fmt.dayTime(call.created_at)}
            {call.duration_s != null && ` · ${clock(call.duration_s)}`}
            {call.outcome && <span className="ml-2 rounded-full bg-teal-100 px-2 py-0.5 text-xs font-medium text-teal-800">{t(`calls.outcome.${call.outcome}`)}</span>}
          </p>
          <p className="line-clamp-2 text-xs text-slate-500">{pick(call.summary, call.summary_zh) || (call.processed_at ? "" : call.status === "completed" ? t("contacts.call.summarising") : t(`calls.status.${call.status}`))}</p>
        </div>
        {open ? <ChevronUp className="h-4 w-4 text-slate-400" /> : <ChevronDown className="h-4 w-4 text-slate-400" />}
      </button>
      {open && (
        <div className="mt-3 space-y-3">
          <div className="flex justify-end">
            <LangTabs lang={lang} setLang={setLang} />
          </div>
          <CallSummary call={call} lang={lang} />
          <Transcript lines={call.transcript || []} lang={lang} applied={call.applied_lessons} themLabel={call.channel === "browser" ? t("contacts.call.you") : call.channel === "rehearsal" ? t("contacts.call.aiBuyer") : t("contacts.call.them")} />
        </div>
      )}
    </div>
  );
}

export default function ContactPanel({ row, onClose, onChanged, startCall }) {
  const { user } = useAuth();
  const isGuest = !!user?.user_id?.startsWith("user_guest_"); // demo visitors: no phone calls
  const { t, fmt, lang, pick, language, mood, zone, person, country: countryName } = useT();
  const { c, company, country } = row;
  const [thread, setThread] = useState(null);
  const [meetings, setMeetings] = useState([]);
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(null);
  const [checkedAt, setCheckedAt] = useState(null);
  const [callMode, setCallMode] = useState(["browser", "rehearsal"].includes(startCall) ? startCall : null); // browser | phone | rehearsal
  const [calls, setCalls] = useState([]);
  const [blocked, setBlocked] = useState(false);
  const [dnc, setDnc] = useState({ reason: null, byOwner: false });

  const load = useCallback(async () => {
    const [t, m, s, k] = await Promise.all([
      api.get(`/outreach/threads/${c.id}`),
      api.get("/outreach/meetings", { params: { contact_id: c.id } }),
      api.get("/outreach/status"),
      api.get("/calls", { params: { contact_id: c.id } }),
    ]);
    setThread(t.data.messages);
    setBlocked(!!t.data.blocked);
    setDnc({ reason: t.data.blocked_reason || null, byOwner: !!t.data.blocked_by_owner });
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

  const toggleBlock = async () => {
    if (!blocked && !window.confirm(t("contacts.blockConfirm"))) return;
    setBusy("block");
    try {
      if (blocked) await api.delete(`/outreach/contacts/${c.id}/block`);
      else await api.post(`/outreach/contacts/${c.id}/block`);
      toast.success(blocked ? t("contacts.unblocked") : t("contacts.blockedNow"));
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
      toast.success(data.new.length > 1 ? t("contacts.newReplies", { n: data.new.length }) : data.new.length ? t("contacts.newReplyOne") : t("contacts.noNewReplies"));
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
          <h2 className="font-display text-xl font-semibold text-slate-900">{person(c.title)}</h2>
          <p className="text-sm text-slate-500">
            {[company?.title, countryName(country?.title)].filter(Boolean).join(" · ")}
            {d.email && ` · ${d.email}`}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <ModeBadge status={status} to={d.email} />
            {blocked && (
              <span className="rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700" data-testid="dnc-chip">
                {t("contacts.dncChip")}
              </span>
            )}
            {blocked && (
              <span className="text-xs text-red-700" data-testid="dnc-reason">
                {dnc.byOwner ? t("contacts.dncByOwner") : (dnc.reason || "").startsWith("Replied:")
                  ? t("contacts.dncAsked", { text: dnc.reason.slice(8).trim() }) : t("contacts.dncOther", { text: dnc.reason || "" })}
              </span>
            )}
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={checkReplies} disabled={!!busy} data-testid="check-replies">
          {busy === "check" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="mr-1.5 h-3.5 w-3.5" />} {t("contacts.checkReplies")}
        </Button>
        {(!blocked || dnc.byOwner) && <Button variant="outline" size="sm" onClick={toggleBlock} disabled={!!busy} title={t("contacts.blockTip")} data-testid="block-contact"
          className={blocked ? "" : "text-red-700 hover:text-red-800"}>
          {busy === "block" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Ban className="mr-1.5 h-3.5 w-3.5" />} {blocked ? t("contacts.unblock") : t("contacts.block")}
        </Button>}
        <button onClick={onClose} aria-label={t("contacts.close")} className="text-slate-400 hover:text-slate-700">
          <X className="h-5 w-5" />
        </button>
      </header>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-white px-5 py-2" data-testid="call-buttons">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">{t("contacts.callLabel")}</span>
        <Button variant="outline" size="sm" onClick={() => setCallMode("browser")} title={t("contacts.callBrowserTip")} data-testid="call-browser">
          <Headphones className="mr-1.5 h-3.5 w-3.5" /> {t("contacts.callBrowser")}
        </Button>
        <Button variant="outline" size="sm" onClick={() => setCallMode("phone")} disabled={isGuest || blocked} title={isGuest ? t("contacts.call.phoneOffDemo") : status?.test_mode ? t("contacts.callPhoneTipTest") : t("contacts.callPhoneTip")} data-testid="call-phone">
          <Phone className="mr-1.5 h-3.5 w-3.5" /> {status?.test_mode ? t("contacts.callPhoneTest") : t("contacts.callPhone")}
        </Button>
        <Button variant="outline" size="sm" onClick={() => setCallMode("rehearsal")} title={t("contacts.rehearseTip")} data-testid="call-rehearse">
          <Bot className="mr-1.5 h-3.5 w-3.5" /> {t("contacts.rehearse")}
        </Button>
      </div>
      {checkedAt && <p className="bg-white px-5 pb-2 text-xs text-slate-400">{t("contacts.lastChecked", { time: fmt.time(checkedAt) })}</p>}

      <div className="flex-1 space-y-3 overflow-y-auto p-5">
        {thread === null && <Loader2 className="mx-auto h-5 w-5 animate-spin text-slate-400" />}
        {thread && visible.length === 0 && drafts.length === 0 && calls.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center">
            <p className="text-sm text-slate-600">{t("contacts.noEmails")}</p>
            <Button className="mt-3 bg-slate-900 text-white hover:bg-slate-800" onClick={writeFirst} disabled={!!busy || blocked} data-testid="write-first">
              {busy === "draft" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <PenLine className="mr-2 h-4 w-4" />} {t("contacts.writeFirst")}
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
          <p className="text-center text-xs text-slate-400">{t("contacts.waiting")}</p>
        )}
      </div>
      {callMode && (
        <LiveCallScreen contact={c} mode={callMode} testMode={status?.test_mode} onClose={() => setCallMode(null)} onEnded={refresh} />
      )}
    </aside>
  );
}
