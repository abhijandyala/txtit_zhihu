import { useCallback, useEffect, useRef, useState } from "react";
import { MessagesSquare, ChevronDown, ChevronUp, Headphones, Loader2, Mic, MicOff, Phone, PhoneOff, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { BrowserCall } from "../../lib/browserCall";
import { api, errMsg } from "../../lib/api";
import { clock, watchCall } from "../../lib/callFeed";
import { CallSummary, LessonList, Transcript } from "./CallParts";
import { useT } from "../../i18n";
import "../landing/landing.css";

const MODES = {
  browser: { icon: Headphones, label: "calls.mode.browser", them: "calls.who.you" },
  phone: { icon: Phone, label: "calls.mode.phone", them: "calls.who.them" },
  rehearsal: { icon: MessagesSquare, label: "calls.mode.rehearsal", them: "calls.who.aiBuyer" },
};

// One screen for every kind of call: start it, watch it live (transcript with English / 中文, the lessons it uses),
// mute or end it, then read what came out of it.
export default function LiveCallScreen({ contact, mode, testMode, onClose, onEnded }) {
  const M = MODES[mode];
  const { t, language } = useT();
  const [callId, setCallId] = useState(null);
  const [phase, setPhase] = useState("starting"); // starting | ringing | live | processing | done
  const [lines, setLines] = useState([]);
  const [info, setInfo] = useState(null);
  const [tools, setTools] = useState([]);
  const [detail, setDetail] = useState(null);
  const [muted, setMuted] = useState(false);
  const [agentTalking, setAgentTalking] = useState(false);
  const [level, setLevel] = useState(0);
  const [startedAt, setStartedAt] = useState(null);
  const [now, setNow] = useState(Date.now());
  const [showLessons, setShowLessons] = useState(true);
  const browser = useRef(null);
  const stopFeed = useRef(null);
  const cut = useRef(new Set());
  const bottom = useRef(null);
  const idRef = useRef(null);

  const loadDetail = useCallback(async () => {
    if (!idRef.current) return;
    const { data } = await api.get(`/calls/${idRef.current}`);
    setDetail(data);
    if (data.processed_at) {
      setPhase("done");
      onEnded?.();
    }
    return data;
  }, [onEnded]);

  const handle = useCallback(
    (e) => {
      switch (e.type) {
        case "started":
          setInfo(e);
          setPhase("live");
          setStartedAt((s) => s || Date.now());
          break;
        case "transcript":
          setLines((ls) => {
            if (ls.some((x) => x.seq === e.seq)) return ls;
            const line = { ...e, interrupted: e.interrupted || cut.current.has(e.item_id) };
            return [...ls, line].sort((a, b) => a.t - b.t);
          });
          break;
        case "translation":
          setLines((ls) => ls.map((x) => (x.seq === e.seq ? { ...x, en: e.en, zh: e.zh } : x)));
          break;
        case "interrupted":
          cut.current.add(e.item_id);
          setLines((ls) => ls.map((x) => (x.item_id && x.item_id === e.item_id ? { ...x, interrupted: true } : x)));
          break;
        case "agent_playing":
          setAgentTalking(e.value);
          break;
        case "tool":
          if (e.name !== "end_call") setTools((t) => (t.some((x) => x.t === e.t && x.name === e.name) ? t : [...t, e]));
          break;
        case "ended":
          setPhase((p) => (p === "done" ? p : "processing"));
          setAgentTalking(false);
          setLevel(0);
          loadDetail().catch(() => {});
          break;
        case "processed":
          loadDetail().catch(() => {});
          break;
        case "error":
          if (e.message) toast.error(e.message);
          break;
        default:
      }
    },
    [loadDetail],
  );

  // start the call exactly once (React's dev mode mounts twice), and tear down only on a real close
  const startedRef = useRef(false);
  const mounts = useRef(0);
  useEffect(() => {
    mounts.current += 1;
    const mine = mounts.current;
    let cancelled = false;
    const teardown = () => {
      cancelled = true;
      stopFeed.current?.();
      browser.current?.cleanup("ended");
    };
    const cleanup = () => setTimeout(() => mounts.current === mine && teardown(), 0);
    if (startedRef.current) return cleanup;
    startedRef.current = true;
    const follow = (id) => {
      idRef.current = id;
      setCallId(id);
      stopFeed.current = watchCall(id, handle);
    };
    (async () => {
      try {
        if (mode === "browser") {
          const call = new BrowserCall({
            onEvent: handle,
            onLevel: setLevel,
            onState: (s) => {
              if (s === "ended" && idRef.current && !stopFeed.current) stopFeed.current = watchCall(idRef.current, handle);
            },
          });
          browser.current = call;
          const c = await call.start(contact.id);
          idRef.current = c.id;
          setCallId(c.id);
        } else if (mode === "phone") {
          const { data } = await api.post("/calls", { contact_id: contact.id, channel: "phone" });
          if (cancelled) return;
          setPhase("ringing");
          follow(data.id);
        } else {
          const { data } = await api.post("/calls/rehearse", { contact_id: contact.id });
          if (cancelled) return;
          follow(data.id);
        }
      } catch (e) {
        if (cancelled) return;
        toast.error(e?.name === "NotAllowedError" ? t("calls.live.micDenied") : errMsg(e));
        browser.current?.cleanup("ended");
        onClose();
      }
    })();
    return cleanup;
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // a phone call that is never answered sends no events: watch its status
  useEffect(() => {
    if (phase !== "ringing" || !callId) return;
    const t = setInterval(async () => {
      const d = await loadDetail().catch(() => null);
      if (d && ["no_answer", "failed"].includes(d.status)) setPhase(d.processed_at ? "done" : "processing");
    }, 3000);
    return () => clearInterval(t);
  }, [phase, callId, loadDetail]);

  // processing: also poll, in case the feed was missed
  useEffect(() => {
    if (phase !== "processing") return;
    const t = setInterval(() => loadDetail().catch(() => {}), 4000);
    return () => clearInterval(t);
  }, [phase, loadDetail]);

  useEffect(() => {
    if (phase !== "live") return;
    const t = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(t);
  }, [phase]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [lines.length, phase]);

  const end = async () => {
    if (mode === "browser") browser.current?.end();
    else if (callId) await api.post(`/calls/${callId}/end`).catch((e) => toast.error(errMsg(e)));
  };

  const toggleMute = () => {
    browser.current?.setMuted(!muted);
    setMuted(!muted);
  };

  const running = phase === "starting" || phase === "ringing" || phase === "live";
  const status = {
    starting: mode === "rehearsal" ? t("calls.live.startingRehearsal") : t("calls.live.connecting"),
    ringing: testMode ? t("calls.live.ringingTest") : t("calls.live.ringing"),
    live: t("calls.live.live"),
    processing: t("calls.live.processing"),
    done: t("calls.live.done"),
  }[phase];
  const lessons = info?.lessons || [];
  const shownLines = detail?.processed_at && detail.transcript?.length ? detail.transcript : lines;

  const dot =
    phase === "live" ? "bg-seal lp-dot" : phase === "done" ? "bg-slate-300" : "bg-slate-400";
  const quietBtn = "h-9 rounded-lg border-hairline bg-white px-3.5 text-sm font-normal text-ink shadow-none hover:bg-paper hover:text-ink";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-3 sm:p-4" data-testid="live-call">
      <div className="flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-panel border border-hairline bg-white shadow-[0_24px_64px_-24px_rgba(39,41,45,0.35)] sm:max-h-[90vh]">
        <header className="flex items-start gap-4 border-b border-hairline px-5 py-5 sm:px-6">
          <div className="min-w-0 flex-1">
            <p className="flex items-center gap-2 text-sm text-body">
              <M.icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
              <span className="min-w-0">{t(M.label)}</span>
            </p>
            <h2 className="mt-2 break-words text-2xl font-medium leading-tight tracking-[-0.02em] text-ink">{contact.title}</h2>
            <p className="mt-1.5 flex items-center gap-2 text-sm tabular-nums text-body" data-testid="call-status">
              <span className={`h-2 w-2 shrink-0 rounded-full ${dot}`} aria-hidden="true" />
              <span className="min-w-0">
                {status}
                {startedAt && ` · ${clock(((phase === "live" ? now : detail?.ended_at ? Date.parse(detail.ended_at) : now) - startedAt) / 1000)}`}
                {info?.language && ` · ${language(info.language)}`}
              </span>
            </p>
          </div>
          {!running && (
            <button
              onClick={onClose}
              aria-label={t("common.close")}
              className="-mr-1.5 grid h-8 w-8 shrink-0 place-items-center rounded-md text-body transition-colors hover:bg-paper hover:text-ink"
            >
              <X className="h-[18px] w-[18px]" strokeWidth={1.75} />
            </button>
          )}
        </header>

        {running && mode === "browser" && (
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 border-b border-hairline px-5 py-2.5 text-xs text-body sm:px-6">
            <span className="flex items-center gap-2">
              <span className={`h-2 w-2 rounded-full ${agentTalking ? "bg-ink" : "bg-slate-300"}`} />
              {agentTalking ? t("calls.live.agentTalking") : t("calls.live.agentListening")}
            </span>
            <span className="flex items-center gap-2">
              <span className="h-1.5 w-16 overflow-hidden rounded-full bg-hairline">
                <span className="block h-full rounded-full bg-ink transition-[width] duration-100" style={{ width: `${Math.min(100, level * 600)}%` }} />
              </span>
              {muted ? t("calls.live.youMuted") : t("calls.live.you")}
            </span>
            <span className="w-full text-slate-500 sm:ml-auto sm:w-auto">{t("calls.live.hint")}</span>
          </div>
        )}

        {lessons.length > 0 && (
          <div className="border-b border-hairline px-5 py-3 sm:px-6" data-testid="lessons-in-use">
            <button
              onClick={() => setShowLessons(!showLessons)}
              aria-expanded={showLessons}
              className="flex w-full items-center justify-between gap-2 text-left text-sm font-medium text-ink transition-colors hover:text-body"
            >
              <span>{t("calls.live.lessonsUsing", { n: lessons.length })}</span>
              {showLessons ? <ChevronUp className="h-4 w-4 shrink-0" strokeWidth={1.75} /> : <ChevronDown className="h-4 w-4 shrink-0" strokeWidth={1.75} />}
            </button>
            {showLessons && (
              <div className="mt-2 max-h-40 overflow-y-auto pr-1">
                <LessonList lessons={lessons} title="" />
              </div>
            )}
          </div>
        )}

        <div className="flex-1 space-y-4 overflow-y-auto bg-paper px-5 py-5 sm:px-6">
          {running && lines.length === 0 && (
            <p className="flex items-center gap-2 text-sm text-body">
              <Loader2 className="h-4 w-4 animate-spin text-slate-400" strokeWidth={1.75} />
              {mode === "phone" ? t("calls.live.phoneFirst") : t("calls.live.agentFirst")}
            </p>
          )}
          <Transcript lines={shownLines} themLabel={t(M.them)} applied={detail?.processed_at ? detail.applied_lessons : null} />
          {tools.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {tools.map((tool, i) => {
                let args = {};
                try {
                  args = JSON.parse(tool.arguments || "{}");
                } catch {}
                const text =
                  tool.name === "note"
                    ? t("calls.live.noted", { fact: args.fact })
                    : tool.name === "book_meeting"
                      ? t("calls.live.heldTime", { start: args.start })
                      : t("calls.live.checkedTimes");
                return (
                  <span key={i} className="inline-flex items-center rounded-md border border-hairline bg-white px-2 py-0.5 text-xs text-body">
                    {text}
                  </span>
                );
              })}
            </div>
          )}
          {detail && !running && <CallSummary call={detail} />}
          <div ref={bottom} />
        </div>

        <footer className="flex items-center gap-2 border-t border-hairline bg-white px-5 py-3.5 sm:px-6">
          {running ? (
            <>
              {mode === "browser" && (
                <Button variant="outline" size="sm" className={quietBtn} onClick={toggleMute} disabled={phase !== "live"} data-testid="call-mute">
                  {muted ? <MicOff strokeWidth={1.75} /> : <Mic strokeWidth={1.75} />} {muted ? t("calls.live.unmute") : t("calls.live.mute")}
                </Button>
              )}
              <Button
                size="sm"
                className="ml-auto h-9 rounded-lg bg-red-600 px-4 text-sm font-medium text-white shadow-none hover:bg-red-700"
                onClick={end}
                disabled={!callId}
                data-testid="call-end"
              >
                <PhoneOff strokeWidth={1.75} /> {t("calls.live.end")}
              </Button>
            </>
          ) : (
            <Button size="sm" variant="outline" className={`ml-auto ${quietBtn}`} onClick={onClose} data-testid="call-close">
              {t("common.close")}
            </Button>
          )}
        </footer>
      </div>
    </div>
  );
}
