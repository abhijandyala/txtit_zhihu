import { useEffect, useMemo, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { MessagesSquare, Headphones, Loader2, Phone, PhoneOff, X } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { clock, watchCall } from "../lib/callFeed";
import { CallSummary, LessonList, OutcomeChip, Transcript } from "../components/calls/CallParts";
import { useStrings } from "../components/landing/shared";
import "../components/landing/landing.css";
import { useT } from "../i18n";
import LoadError from "../components/LoadError";

const ICON = { phone: Phone, browser: Headphones, rehearsal: MessagesSquare };
const FILTERS = ["all", "phone", "browser", "rehearsal"];

function statusLabel(t, s) {
  const k = `calls.status.${s}`;
  const v = t(k);
  return v === k ? String(s).replace("_", " ") : v;
}

function learnedCount(c) {
  const l = c.learned || {};
  return (l.created?.length || 0) + (l.strengthened?.length || 0) + (l.weakened?.length || 0);
}

// Every call: who, how, how long, how it went, what it used and taught. Click one to read it.
export default function Calls() {
  const [calls, setCalls] = useState(null);
  const [filter, setFilter] = useState("all");
  const [openId, setOpenId] = useState(null);
  const { t, fmt, language, pick, person } = useT();
  const s = useStrings({
    en: { calls: "Calls", completed: "Completed", practice: "Practice", learned: "Lessons learned", log: "Call log" },
    zh: { calls: "通话", completed: "已完成", practice: "练习", learned: "学到的经验", log: "通话记录" },
  });

  const [loadErr, setLoadErr] = useState(null);
  const loaded = useRef(false); // the 15 s refresh runs the first render's load(): read "already loaded" from a ref
  const load = () =>
    api
      .get("/calls")
      .then(({ data }) => {
        loaded.current = true;
        setCalls(data.calls);
        setLoadErr(null);
      })
      .catch((e) => {
        if (!loaded.current) setLoadErr(errMsg(e)); // a later refresh failing keeps what's shown
      });

  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const shown = useMemo(() => (calls || []).filter((c) => filter === "all" || c.channel === filter), [calls, filter]);
  const open = (calls || []).find((c) => c.id === openId);

  // a call that is still running (e.g. after a reload): follow its live feed, then load the finished call
  const running = !!open && !open.processed_at && ["queued", "initiated", "ringing", "in_progress", "completed"].includes(open.status);
  const [live, setLive] = useState({ id: null, lines: [], ended: false });
  useEffect(() => {
    if (!running) return undefined;
    const id = openId;
    setLive({ id, lines: [], ended: false });
    const stop = watchCall(id, (e) => {
      if (e.type === "transcript")
        setLive((s) => (s.id !== id ? s : { ...s, lines: [...s.lines.filter((l) => l.seq !== e.seq), e].sort((a, b) => a.t - b.t) }));
      if (e.type === "translation")
        setLive((s) => (s.id !== id ? s : { ...s, lines: s.lines.map((l) => (l.seq === e.seq ? { ...l, en: e.en ?? l.en, zh: e.zh ?? l.zh } : l)) }));
      if (e.type === "ended") setLive((s) => (s.id !== id ? s : { ...s, ended: true }));
      if (e.type === "processed") load();
    });
    return stop;
  }, [openId, running]); // eslint-disable-line react-hooks/exhaustive-deps
  const liveLines = live.id === openId ? live.lines : [];
  const endCall = () => api.post(`/calls/${openId}/end`).catch((e) => toast.error(errMsg(e)));

  if (loadErr && !calls) return <LoadError error={loadErr} onRetry={() => { setLoadErr(null); load(); }} />;
  if (!calls)
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" strokeWidth={1.75} />
      </div>
    );

  const stats = [
    [s.calls, calls.length],
    [s.completed, calls.filter((c) => c.status === "completed").length],
    [s.practice, calls.filter((c) => c.channel === "browser" || c.channel === "rehearsal").length],
    [s.learned, calls.reduce((n, c) => n + learnedCount(c), 0)],
  ];
  const detailLines = open ? (open.transcript?.length ? open.transcript : liveLines) : [];

  return (
    <div className="w-full space-y-6 px-4 py-6 sm:px-5 sm:py-8 lg:px-6" data-testid="page-calls">
      <h1 className="break-words pt-2 text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink sm:text-[40px]">{t("calls.title")}</h1>

      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-panel border border-hairline bg-hairline sm:grid-cols-4" data-testid="calls-stats">
        {stats.map(([label, n]) => (
          <div key={label} className="bg-white p-4 sm:p-5">
            <p className="text-sm text-body">{label}</p>
            <p className="mt-1 text-2xl font-normal leading-tight tracking-[-0.02em] tabular-nums text-ink">{n}</p>
          </div>
        ))}
      </div>

      <section className="overflow-hidden rounded-panel border border-hairline bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-5 py-4">
          <h2 className="flex items-baseline gap-3 text-lg font-medium tracking-[-0.01em] text-ink">
            {s.log}
            <span className="text-sm font-normal tabular-nums text-body">{shown.length}</span>
          </h2>
          <div className="flex rounded-lg border border-hairline p-0.5">
            {FILTERS.map((k) => (
              <button
                key={k}
                onClick={() => setFilter(k)}
                className={`h-8 rounded-md px-3 text-sm transition-colors ${filter === k ? "bg-ink text-white" : "text-body hover:text-ink"}`}
              >
                {t(`calls.filter.${k}`)}
              </button>
            ))}
          </div>
        </div>

        {shown.length === 0 ? (
          <div className="px-5 py-12 text-center text-[15px] text-body">
            {t("calls.empty.before")}
            <Link to="/contacts" className="text-ink underline decoration-slate-300 underline-offset-4 hover:decoration-ink">
              {t("calls.empty.link")}
            </Link>
            {t("calls.empty.after")}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm" data-testid="calls-table">
              <thead>
                <tr className="border-b border-hairline text-body">
                  <th className="px-5 py-2.5 font-normal">{t("calls.col.contact")}</th>
                  <th className="px-5 py-2.5 font-normal">{t("calls.col.channel")}</th>
                  <th className="px-5 py-2.5 font-normal">{t("calls.col.when")}</th>
                  <th className="px-5 py-2.5 font-normal">{t("calls.col.length")}</th>
                  <th className="px-5 py-2.5 font-normal">{t("calls.col.outcome")}</th>
                  <th className="whitespace-nowrap px-5 py-2.5 font-normal">{t("calls.col.lessons")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {shown.map((c) => {
                  const Icon = ICON[c.channel];
                  return (
                    <tr
                      key={c.id}
                      className={`cursor-pointer transition-colors hover:bg-paper ${c.id === openId ? "bg-paper" : ""}`}
                      onClick={() => setOpenId(c.id)}
                      data-testid="call-row"
                    >
                      <td className="min-w-[200px] px-5 py-3">
                        <p className="text-ink">{person(c.contact_title) || "—"}</p>
                        <p className="mt-0.5 text-xs text-slate-500">{c.company_title || ""}</p>
                      </td>
                      <td className="px-5 py-3 text-body">
                        <span className="flex items-center gap-2 whitespace-nowrap">
                          <Icon className="h-4 w-4 shrink-0 text-body" strokeWidth={1.75} /> {t(`calls.channel.${c.channel}`)}
                        </span>
                        {c.channel === "phone" && c.test_mode && <span className="mt-0.5 block pl-6 text-xs text-slate-500">{t("calls.testRang")}</span>}
                      </td>
                      <td className="whitespace-nowrap px-5 py-3 text-body">{fmt.dayTime(c.created_at)}</td>
                      <td className="whitespace-nowrap px-5 py-3 tabular-nums text-body">{c.duration_s != null ? clock(c.duration_s) : "—"}</td>
                      <td className="px-5 py-3">
                        {c.outcome ? <OutcomeChip outcome={c.outcome} /> : <span className="text-xs text-slate-500">{statusLabel(t, c.status)}</span>}
                        {c.processed_at == null && c.status === "completed" && <span className="ml-1.5 text-xs text-slate-500">{t("calls.summarising")}</span>}
                      </td>
                      <td className="whitespace-nowrap px-5 py-3 tabular-nums text-body">
                        {(c.briefing_lesson_ids || []).length} / {learnedCount(c)}
                        {c.learned?.source === "practice" && (
                          <span className="lp-mono ml-2 inline-flex h-5 items-center rounded border border-hairline px-1.5 align-[1px] text-[10px] uppercase leading-none tracking-[0.06em] text-slate-500">
                            {t("calls.practiceTag")}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {open && (
        <aside
          className="fixed inset-y-0 right-0 z-40 flex w-full max-w-2xl flex-col border-l border-hairline bg-white shadow-[-24px_0_64px_-32px_rgba(39,41,45,0.25)]"
          data-testid="call-detail"
        >
          <header className="flex items-start gap-4 border-b border-hairline px-5 py-5 sm:px-6">
            <div className="min-w-0 flex-1">
              <p className="text-sm text-body">
                {t(`calls.channel.${open.channel}`)}
                {open.persona && open.channel === "rehearsal" && ` · ${pick(open.persona, open.persona_zh)}`}
              </p>
              <h2 className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-2xl font-medium leading-tight tracking-[-0.02em] text-ink">
                <Link to={`/contacts?open=${open.contact_id}`} className="break-words hover:underline hover:decoration-slate-300 hover:underline-offset-4" data-testid="call-detail-contact">
                  {person(open.contact_title)}
                </Link>
                {running && (
                  <span className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md bg-fill px-2 py-0.5 text-xs font-normal tracking-normal text-ink" data-testid="call-detail-live">
                    <span className={`h-1.5 w-1.5 rounded-full ${live.ended || open.status === "completed" ? "bg-slate-400" : "lp-dot bg-seal"}`} />
                    {live.ended || open.status === "completed" ? t("calls.live.processing") : t("calls.live.live")}
                  </span>
                )}
              </h2>
              <p className="mt-1.5 text-sm text-body">{[open.company_title, language(open.language), fmt.dayTime(open.created_at)].filter(Boolean).join(" · ")}</p>
            </div>
            <button
              onClick={() => setOpenId(null)}
              aria-label={t("common.close")}
              className="-mr-1.5 grid h-8 w-8 shrink-0 place-items-center rounded-md text-body transition-colors hover:bg-paper hover:text-ink"
            >
              <X className="h-[18px] w-[18px]" strokeWidth={1.75} />
            </button>
          </header>
          <div className="flex-1 space-y-4 overflow-y-auto px-5 py-5 sm:px-6">
            {running && !live.ended && open.status !== "completed" && open.channel !== "browser" && (
              <button
                onClick={endCall}
                className="inline-flex h-9 items-center gap-2 rounded-lg bg-red-600 px-4 text-sm font-medium text-white transition-colors hover:bg-red-700"
                data-testid="call-detail-end"
              >
                <PhoneOff className="h-4 w-4" strokeWidth={1.75} /> {t("calls.live.end")}
              </button>
            )}
            {!running && <CallSummary call={open} />}
            {open.used_lessons?.length > 0 && (
              <section className="rounded-panel border border-hairline bg-white p-5 sm:p-6">
                <LessonList lessons={open.used_lessons} title={t("calls.lessonsUsed", { n: open.used_lessons.length })} />
              </section>
            )}
            <div className={detailLines.length ? "rounded-panel border border-hairline bg-paper p-4 sm:p-5" : ""}>
              <Transcript
                lines={detailLines}
                applied={open.applied_lessons}
                themLabel={open.channel === "browser" ? t("calls.who.you") : open.channel === "rehearsal" ? t("calls.who.aiBuyer") : t("calls.who.them")}
              />
            </div>
          </div>
        </aside>
      )}
    </div>
  );
}
