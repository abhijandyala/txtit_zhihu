import { useCallback, useEffect, useRef, useState } from "react";
import { Bot, ChevronDown, ChevronUp, Headphones, Loader2, Mic, MicOff, Phone, PhoneOff, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { BrowserCall } from "../../lib/browserCall";
import { api, errMsg } from "../../lib/api";
import { clock, watchCall } from "../../lib/callFeed";
import { CallSummary, LangTabs, LessonList, Transcript } from "./CallParts";

const MODES = {
  browser: { icon: Headphones, label: "Practice call · you play the buyer", them: "You" },
  phone: { icon: Phone, label: "Phone call", them: "Them" },
  rehearsal: { icon: Bot, label: "Rehearsal · the AI buyer answers", them: "AI buyer" },
};

// One screen for every kind of call: start it, watch it live (transcript with English / 中文, the lessons it uses),
// mute or end it, then read what came out of it.
export default function LiveCallScreen({ contact, mode, testMode, onClose, onEnded }) {
  const M = MODES[mode];
  const [callId, setCallId] = useState(null);
  const [phase, setPhase] = useState("starting"); // starting | ringing | live | processing | done
  const [lines, setLines] = useState([]);
  const [info, setInfo] = useState(null);
  const [tools, setTools] = useState([]);
  const [detail, setDetail] = useState(null);
  const [lang, setLang] = useState("en");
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
        toast.error(e?.name === "NotAllowedError" ? "Allow the microphone to talk with the agent." : errMsg(e));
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
    starting: mode === "rehearsal" ? "Starting the rehearsal…" : "Connecting…",
    ringing: testMode ? "Ringing your phone (test mode)…" : "Ringing…",
    live: "Live",
    processing: "Call ended · summarising and learning…",
    done: "Call ended",
  }[phase];
  const lessons = info?.lessons || [];
  const shownLines = detail?.processed_at && detail.transcript?.length ? detail.transcript : lines;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" data-testid="live-call">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <header className="flex items-start gap-3 border-b border-slate-200 px-5 py-4">
          <M.icon className="mt-1 h-5 w-5 text-teal-700" />
          <div className="min-w-0 flex-1">
            <p className="text-xs font-semibold uppercase tracking-wide text-teal-700">{M.label}</p>
            <h2 className="font-display text-lg font-semibold text-slate-900">{contact.title}</h2>
            <p className="text-sm text-slate-500" data-testid="call-status">
              {status}
              {startedAt && ` · ${clock(((phase === "live" ? now : detail?.ended_at ? Date.parse(detail.ended_at) : now) - startedAt) / 1000)}`}
              {info?.language && ` · ${info.language}`}
            </p>
          </div>
          <LangTabs lang={lang} setLang={setLang} />
          {!running && (
            <button onClick={onClose} aria-label="Close" className="text-slate-400 hover:text-slate-700">
              <X className="h-5 w-5" />
            </button>
          )}
        </header>

        {running && mode === "browser" && (
          <div className="flex items-center gap-4 border-b border-slate-100 bg-slate-50 px-5 py-2 text-xs text-slate-600">
            <span className="flex items-center gap-1.5">
              <span className={`h-2.5 w-2.5 rounded-full ${agentTalking ? "animate-pulse bg-teal-600" : "bg-slate-300"}`} />
              Agent {agentTalking ? "talking" : "listening"}
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-16 overflow-hidden rounded bg-slate-200">
                <span className="block h-full bg-slate-700" style={{ width: `${Math.min(100, level * 600)}%` }} />
              </span>
              You {muted ? "(muted)" : ""}
            </span>
            <span className="ml-auto text-slate-400">Answer in any language; talk over it any time.</span>
          </div>
        )}

        {lessons.length > 0 && (
          <div className="border-b border-slate-100 px-5 py-2" data-testid="lessons-in-use">
            <button onClick={() => setShowLessons(!showLessons)} className="flex w-full items-center gap-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Lessons this call is using ({lessons.length}) {showLessons ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
            {showLessons && (
              <div className="mt-1 max-h-32 overflow-y-auto">
                <LessonList lessons={lessons} title="" />
              </div>
            )}
          </div>
        )}

        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {running && lines.length === 0 && (
            <p className="flex items-center gap-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              {mode === "phone" ? "When you answer, the agent speaks first." : "The agent speaks first."}
            </p>
          )}
          <Transcript lines={shownLines} lang={lang} themLabel={M.them} />
          {tools.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {tools.map((t, i) => {
                let args = {};
                try {
                  args = JSON.parse(t.arguments || "{}");
                } catch {}
                const text =
                  t.name === "note" ? `Noted: ${args.fact}` : t.name === "book_meeting" ? `Held a time: ${args.start} (pending your approval)` : "Checked times";
                return (
                  <span key={i} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                    {text}
                  </span>
                );
              })}
            </div>
          )}
          {detail && !running && <CallSummary call={detail} lang={lang} />}
          <div ref={bottom} />
        </div>

        <footer className="flex items-center gap-2 border-t border-slate-200 px-5 py-3">
          {running ? (
            <>
              {mode === "browser" && (
                <Button variant="outline" size="sm" onClick={toggleMute} disabled={phase !== "live"} data-testid="call-mute">
                  {muted ? <MicOff className="mr-1.5 h-4 w-4" /> : <Mic className="mr-1.5 h-4 w-4" />} {muted ? "Unmute" : "Mute"}
                </Button>
              )}
              <Button size="sm" className="ml-auto bg-red-600 text-white hover:bg-red-700" onClick={end} disabled={!callId} data-testid="call-end">
                <PhoneOff className="mr-1.5 h-4 w-4" /> End call
              </Button>
            </>
          ) : (
            <Button size="sm" className="ml-auto" variant="outline" onClick={onClose} data-testid="call-close">
              Close
            </Button>
          )}
        </footer>
      </div>
    </div>
  );
}
