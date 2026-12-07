import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Ban, MessagesSquare, CalendarCheck, CalendarPlus, ChevronDown, ChevronUp, FlaskConical, Headphones, Loader2, Mail, PenLine, Phone, RefreshCw, Send, BookOpenCheck, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Textarea } from "../ui/textarea";
import DraftEditor, { BTN_OUTLINE, BTN_PRIMARY, EYEBROW, ModeBadge, Segmented } from "./DraftEditor";
import LiveCallScreen from "../calls/LiveCallScreen";
import { CallSummary, LangTabs, Transcript } from "../calls/CallParts";
import { clock } from "../../lib/callFeed";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { useAuth } from "../../context/AuthContext";
import "../landing/landing.css";

// Booked's panel language: white cards, hairline borders, 12px radius, no shadows.
const CARD = "rounded-panel border border-hairline bg-white p-4 sm:p-5";
const CHIP = "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs leading-4";
const ICON = { strokeWidth: 1.75 };

// Reply intents as Booked chips: ink text on fill; vermilion-soft when they want to talk, red when they asked to stop.
const INTENT = {
  interested: "plain",
  wants_call: "hot",
  proposes_time: "hot",
  question: "plain",
  not_now: "quiet",
  stop: "stop",
  out_of_office: "quiet",
  other: "quiet",
};

function Sent({ m }) {
  const { t, fmt, language } = useT();
  const [tab, setTab] = useState("orig");
  const text = tab === "orig" ? m.body : tab === "en" ? m.body_en : m.body_zh;
  return (
    <div className={`${CARD} sm:ml-10`} data-testid="msg-out">
      <div className="mb-3 flex flex-wrap items-center gap-x-2 gap-y-1.5">
        <p className={`${EYEBROW} flex min-w-0 items-center gap-x-1.5`}>
          <Send className="h-3 w-3 shrink-0" {...ICON} />
          <span>
            {m.kind === "invite" ? t("contacts.sent.invite") : t("contacts.sent.you")} · {fmt.dayTime(m.sent_at || m.created_at)}
          </span>
        </p>
        <Segmented
          className="ml-auto"
          value={tab}
          onChange={setTab}
          options={[
            ["orig", language(m.language) || t("contacts.original")],
            ["en", "EN"],
            ["zh", "中文"],
          ]}
        />
      </div>
      <p className="text-[15px] font-medium leading-snug text-ink">{tab === "en" && m.subject_en ? m.subject_en : tab === "zh" && m.subject_zh ? m.subject_zh : m.subject}</p>
      <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-relaxed text-body">{text || m.body}</p>
    </div>
  );
}

function Received({ m }) {
  const { t, fmt, pick, mood, zone } = useT();
  const c = m.classification || {};
  const intent = INTENT[c.intent] ? c.intent : "other";
  const label = t(`contacts.intent.${intent}`);
  const tone = INTENT[intent];
  const learned = c.learned ? [...(c.learned.created || []), ...(c.learned.strengthened || [])] : [];
  return (
    <div className={`${CARD} sm:mr-10`} data-testid="msg-in">
      <div className="mb-3 flex flex-wrap items-center gap-x-2 gap-y-1.5">
        <p className={`${EYEBROW} flex items-center gap-1.5`}>
          <Mail className="h-3 w-3 shrink-0" {...ICON} /> {t("contacts.theyReplied")} · {fmt.dayTime(m.sent_at || m.created_at)}
        </p>
        {c.intent && (
          <span className={`${CHIP} ${tone === "hot" ? "bg-seal-soft font-medium text-seal-deep" : tone === "stop" ? "bg-fill text-red-700" : tone === "quiet" ? "bg-fill text-body" : "bg-fill text-ink"}`} data-testid="intent-chip">
            {label}
          </span>
        )}
        {c.mood && <span className="text-xs text-slate-400">{t("contacts.mood", { mood: mood(c.mood) })}</span>}
      </div>
      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-ink">{m.body}</p>
      {c.summary && (
        <div className="mt-3 space-y-1 rounded-lg bg-canvas p-3 text-[13px] leading-5 text-body">
          <p>{pick(c.summary, c.summary_zh)}</p>
          {(c.times || []).filter((x) => x.start_local).map((x) => (
            <p key={x.start_local} className="font-medium text-ink">
              {t("contacts.proposed", { text: x.as_written, start: x.start_local.replace("T", " "), tz: zone(x.timezone) })}
            </p>
          ))}
        </div>
      )}
      {learned.length > 0 && (
        <Link to={`/playbook?glow=${learned.join(",")}`} className="mt-3 inline-flex items-center gap-1.5 text-xs text-ink underline decoration-slate-300 underline-offset-4 hover:decoration-ink" data-testid="learned-link">
          <BookOpenCheck className="h-3.5 w-3.5 text-body" {...ICON} /> {learned.length > 1 ? t("contacts.taughtMany", { n: learned.length }) : t("contacts.taughtOne")}
        </Link>
      )}
      {c.blocked && <p className="mt-3 text-xs text-red-700">{t("contacts.blocked")}</p>}
    </div>
  );
}

function MeetingCard({ m, onChanged }) {
  const { t, lang } = useT();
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
  const invited = m.status === "invited";
  return (
    <div className={`rounded-panel border bg-white p-4 sm:p-5 ${invited ? "border-ink" : "border-hairline"}`} data-testid="meeting-card">
      <div className="flex items-start gap-3">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-canvas text-ink">
          <CalendarCheck className="h-4 w-4" {...ICON} />
        </span>
        <div className="min-w-0 flex-1">
          <p className={invited ? "text-xs font-medium leading-4 text-ink" : EYEBROW}>{invited ? t("contacts.meeting.inviteSent") : t("contacts.meeting.notSent")}</p>
          <p className="mt-1 break-words text-[15px] font-medium leading-snug text-ink">{m.title}</p>
        </div>
      </div>
      <div className="mt-4 grid gap-2 text-sm text-body sm:grid-cols-2">
        <p>
          {t("contacts.meeting.theirTime")} <b className="font-medium text-ink">{(lang === "zh" && m.contact_local_zh) || m.contact_local}</b>
        </p>
        <p>
          {t("contacts.meeting.yourTime")} <b className="font-medium text-ink">{lang === "zh" && m.owner_local_zh ? m.owner_local_zh : m.owner_local}</b>
        </p>
      </div>
      {m.outside_hours && <p className="mt-2 text-xs text-amber-700">{t("contacts.meeting.outside")}</p>}
      {m.status === "pending" && (
        <Button className={`mt-4 ${BTN_PRIMARY}`} disabled={busy} onClick={confirm} data-testid="send-invite">
          {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />} {t("contacts.meeting.approve")}
        </Button>
      )}
    </div>
  );
}

function TimeOptions({ contactId, onBooked }) {
  const { t, pick, lang, zone } = useT();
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
    <div className={`${CARD} text-sm`} data-testid="time-options">
      <p className="text-[15px] font-medium leading-snug text-ink">{t("contacts.slots.title")}</p>
      <p className="mt-1.5 text-[13px] leading-5 text-body">
        {t("contacts.slots.window", { theirs: data.window_contact, tz: zone(data.contact_timezone), yours: data.owner_hours, ownerTz: zone(data.owner_timezone) })}
      </p>
      {data.note && <p className="mt-1.5 text-xs text-amber-700" data-testid="slots-note">{pick(data.note, data.note_zh)}</p>}
      <ul className="mt-3 divide-y divide-hairline border-t border-hairline">
        {data.slots.map((s) => (
          <li key={s.start_utc} className="flex items-center gap-3 py-2.5">
            <span className="min-w-0 flex-1 text-ink">
              {(lang === "zh" && s.contact_local_zh) || s.contact_local} <span className="text-slate-400">= {pick(s.owner_local, s.owner_local_zh)}</span>
              {s.outside_for && (
                <span className={`${CHIP} ml-2 bg-fill text-amber-700`} data-testid="slot-outside">
                  {t(`contacts.slots.outside.${s.outside_for}`)}
                </span>
              )}
            </span>
            <Button
              variant="outline"
              size="icon"
              className="h-8 w-8 shrink-0 rounded-lg border-hairline bg-white text-ink shadow-none hover:bg-canvas"
              disabled={!!busy}
              onClick={() => book(s)}
              title={t("contacts.slots.book")}
              aria-label={t("contacts.slots.book")}
              data-testid="book-slot"
            >
              {busy === s.start_utc ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CalendarPlus className="h-3.5 w-3.5" {...ICON} />}
            </Button>
          </li>
        ))}
        {data.slots.length === 0 && <li className="py-2.5 text-body">{t("contacts.slots.none")}</li>}
      </ul>
    </div>
  );
}

function SimulateReply({ lastSent, onDone }) {
  const { t } = useT();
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
    <details className="rounded-panel border border-dashed border-slate-300 bg-white p-4 text-sm">
      <summary className={`${EYEBROW} flex cursor-pointer items-center gap-1.5`}>
        <FlaskConical className="h-3.5 w-3.5" {...ICON} /> {t("contacts.sim.title")}
      </summary>
      <Textarea
        rows={3}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={t("contacts.sim.placeholder")}
        className="mt-3 rounded-lg border-hairline bg-white shadow-none focus-visible:ring-ink"
        data-testid="simulate-text"
      />
      <Button className={`mt-3 ${BTN_OUTLINE}`} variant="outline" disabled={busy || !text.trim()} onClick={run} data-testid="simulate-send" aria-label={t("contacts.sim.send")} title={t("contacts.sim.send")}>
        {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />} {t("contacts.sim.run")}
      </Button>
    </details>
  );
}

// The side panel for one contact: the email thread, drafts to approve, call times and meetings.
// A call in the contact's thread: what kind, when, how it went; open it for the summary and transcript.
function CallCard({ call }) {
  const { t, lang: appLang, fmt, pick } = useT();
  const [open, setOpen] = useState(false);
  const [lang, setLang] = useState(appLang);
  const Icon = call.channel === "phone" ? Phone : call.channel === "rehearsal" ? MessagesSquare : Headphones;
  return (
    <div className={CARD} data-testid="call-card">
      <button onClick={() => setOpen(!open)} className="flex w-full items-start gap-3 text-left">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-canvas text-ink">
          <Icon className="h-4 w-4" {...ICON} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className={EYEBROW}>
              {t(`calls.channel.${call.channel}`)} · {fmt.dayTime(call.created_at)}
              {call.duration_s != null && ` · ${clock(call.duration_s)}`}
            </span>
            {call.outcome && <span className={`${CHIP} bg-fill font-medium text-ink`}>{t(`calls.outcome.${call.outcome}`)}</span>}
          </p>
          <p className="mt-1.5 line-clamp-2 text-sm leading-5 text-body">
            {pick(call.summary, call.summary_zh) || (call.processed_at ? "" : call.status === "completed" ? t("contacts.call.summarising") : t(`calls.status.${call.status}`))}
          </p>
        </div>
        {open ? <ChevronUp className="mt-1 h-4 w-4 shrink-0 text-slate-400" {...ICON} /> : <ChevronDown className="mt-1 h-4 w-4 shrink-0 text-slate-400" {...ICON} />}
      </button>
      {open && (
        <div className="mt-4 space-y-3 border-t border-hairline pt-4">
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
  const { t, person, country: countryName } = useT();
  const { c, company, country } = row;
  const [thread, setThread] = useState(null);
  const [meetings, setMeetings] = useState([]);
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(null);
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
    <aside
      className="fixed inset-y-0 right-0 z-40 flex w-full max-w-3xl flex-col border-l border-hairline bg-paper shadow-[0_0_48px_rgba(39,41,45,0.08)] xl:shadow-none"
      data-testid="contact-panel"
    >
      <header className="relative border-b border-hairline bg-white px-5 pb-5 pt-6 sm:px-8 sm:pt-7">
        <button
          onClick={onClose}
          aria-label={t("contacts.close")}
          className="absolute right-3 top-3 rounded-md p-1.5 text-body transition-colors hover:bg-canvas hover:text-ink sm:right-4 sm:top-4"
        >
          <X className="h-4 w-4" {...ICON} />
        </button>
        <div className="flex flex-col gap-4 pr-8 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <h2 className="break-words text-2xl font-medium leading-tight tracking-[-0.02em] text-ink">{person(c.title)}</h2>
            <p className="mt-1.5 text-sm leading-5 text-body [overflow-wrap:anywhere]">
              {[company?.title, countryName(country?.title)].filter(Boolean).join(" · ")}
              {d.email && ` · ${d.email}`}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <ModeBadge status={status} to={d.email} />
              {blocked && (
                <span className={`${CHIP} bg-fill font-medium text-red-700`} data-testid="dnc-chip">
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
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button variant="outline" onClick={checkReplies} disabled={!!busy} className={BTN_OUTLINE} data-testid="check-replies">
              {busy === "check" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5 text-body" {...ICON} />} {t("contacts.checkReplies")}
            </Button>
            {(!blocked || dnc.byOwner) && (
              <Button
                variant="outline"
                onClick={toggleBlock}
                disabled={!!busy}
                title={t("contacts.blockTip")}
                data-testid="block-contact"
                className={`${BTN_OUTLINE} ${blocked ? "" : "text-red-700 hover:text-red-800"}`}
              >
                {busy === "block" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Ban className="h-3.5 w-3.5" {...ICON} />} {blocked ? t("contacts.unblock") : t("contacts.block")}
              </Button>
            )}
          </div>
        </div>
      </header>
      <div className="border-b border-hairline bg-white px-5 py-3 sm:px-8">
        <div className="flex flex-wrap items-center gap-2" data-testid="call-buttons">
          <Button onClick={() => setCallMode("browser")} title={t("contacts.callBrowserTip")} className={BTN_PRIMARY} data-testid="call-browser">
            <Headphones className="h-3.5 w-3.5" {...ICON} /> {t("contacts.callBrowser")}
          </Button>
          <Button
            variant="outline"
            onClick={() => setCallMode("phone")}
            disabled={isGuest || blocked}
            title={isGuest ? t("contacts.call.phoneOffDemo") : status?.test_mode ? t("contacts.callPhoneTipTest") : t("contacts.callPhoneTip")}
            className={BTN_OUTLINE}
            data-testid="call-phone"
          >
            <Phone className="h-3.5 w-3.5 text-body" {...ICON} /> {status?.test_mode ? t("contacts.callPhoneTest") : t("contacts.callPhone")}
          </Button>
          <Button variant="outline" onClick={() => setCallMode("rehearsal")} title={t("contacts.rehearseTip")} className={BTN_OUTLINE} data-testid="call-rehearse">
            <MessagesSquare className="h-3.5 w-3.5 text-body" {...ICON} /> {t("contacts.rehearse")}
          </Button>
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-5 sm:px-8 sm:py-6">
        {thread === null && <Loader2 className="mx-auto h-5 w-5 animate-spin text-slate-400" />}
        {thread && visible.length === 0 && drafts.length === 0 && calls.length === 0 && (
          <div className="rounded-panel border border-hairline bg-white p-8 text-center">
            <p className="mx-auto max-w-md text-sm leading-relaxed text-body">{t("contacts.noEmails")}</p>
            <Button className={`mt-5 ${BTN_PRIMARY}`} onClick={writeFirst} disabled={!!busy || blocked} data-testid="write-first">
              {busy === "draft" ? <Loader2 className="h-4 w-4 animate-spin" /> : <PenLine className="h-4 w-4" {...ICON} />} {t("contacts.writeFirst")}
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
          <p className={`${EYEBROW} pt-2 text-center`}>{t("contacts.waiting")}</p>
        )}
      </div>
      {callMode && (
        <LiveCallScreen contact={c} mode={callMode} testMode={status?.test_mode} onClose={() => setCallMode(null)} onEnded={refresh} />
      )}
    </aside>
  );
}
