import { useEffect, useMemo, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { Bot, Headphones, Loader2, Phone, X } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { clock, watchCall } from "../lib/callFeed";
import { CallSummary, LessonList, Transcript } from "../components/calls/CallParts";
import { useT } from "../i18n";
import LoadError from "../components/LoadError";

const ICON = { phone: Phone, browser: Headphones, rehearsal: Bot };
const FILTERS = ["all", "phone", "browser", "rehearsal"];
const OUTCOMES = ["meeting_booked", "samples_requested", "quote_requested", "info_by_email", "follow_up_with_team", "call_back_later", "not_interested", "wrong_person", "no_answer", "other"];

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
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      </div>
    );

  return (
    <div className="mx-auto max-w-5xl px-8 py-10" data-testid="page-calls">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="font-display text-3xl font-bold text-slate-900">
            {t("calls.title")}
          </h1>
          <p className="mt-1 text-slate-600">{t("calls.subtitle")}</p>
        </div>
        <div className="flex gap-1 text-sm">
          {FILTERS.map((k) => (
            <button key={k} onClick={() => setFilter(k)} className={`rounded-full px-3 py-1 ${filter === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
              {t(`calls.filter.${k}`)}
            </button>
          ))}
        </div>
      </div>

      {shown.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          {t("calls.empty.before")}<Link to="/contacts" className="text-teal-700 hover:underline">{t("calls.empty.link")}</Link>{t("calls.empty.after")}
        </div>
      ) : (
        <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <table className="w-full text-sm" data-testid="calls-table">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">{t("calls.col.contact")}</th>
                <th className="px-4 py-3">{t("calls.col.channel")}</th>
                <th className="px-4 py-3">{t("calls.col.when")}</th>
                <th className="px-4 py-3">{t("calls.col.length")}</th>
                <th className="px-4 py-3">{t("calls.col.outcome")}</th>
                <th className="px-4 py-3">{t("calls.col.lessons")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((c) => {
                const Icon = ICON[c.channel];
                return (
                  <tr key={c.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setOpenId(c.id)} data-testid="call-row">
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900">{person(c.contact_title) || "—"}</p>
                      <p className="text-xs text-slate-500">{c.company_title || ""}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      <span className="flex items-center gap-1.5">
                        <Icon className="h-3.5 w-3.5 text-teal-700" /> {t(`calls.channel.${c.channel}`)}
                      </span>
                      {c.channel === "phone" && c.test_mode && <span className="text-xs text-amber-700">{t("calls.testRang")}</span>}
                    </td>
                    <td className="px-4 py-3 text-slate-600">{fmt.dayTime(c.created_at)}</td>
                    <td className="px-4 py-3 text-slate-600">{c.duration_s != null ? clock(c.duration_s) : "—"}</td>
                    <td className="px-4 py-3">
                      {c.outcome ? (
                        <span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs font-medium text-teal-800">{OUTCOMES.includes(c.outcome) ? t(`calls.outcome.${c.outcome}`) : c.outcome}</span>
                      ) : (
                        <span className="text-xs text-slate-400">{statusLabel(t, c.status)}</span>
                      )}
                      {c.processed_at == null && c.status === "completed" && <span className="ml-1 text-xs text-slate-400">{t("calls.summarising")}</span>}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {(c.briefing_lesson_ids || []).length} / {learnedCount(c)}
                      {c.learned?.source === "practice" && <span className="ml-1 text-xs text-violet-700">{t("calls.practiceTag")}</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {open && (
        <aside className="fixed inset-y-0 right-0 z-40 flex w-full max-w-2xl flex-col border-l border-slate-200 bg-slate-50 shadow-2xl" data-testid="call-detail">
          <header className="flex items-start gap-3 border-b border-slate-200 bg-white px-5 py-4">
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold uppercase tracking-wide text-teal-700">
                {t(`calls.channel.${open.channel}`)}
                {open.persona && open.channel === "rehearsal" && ` · ${pick(open.persona, open.persona_zh)}`}
              </p>
              <h2 className="font-display text-xl font-semibold text-slate-900">
                <Link to={`/contacts?open=${open.contact_id}`} className="hover:underline" data-testid="call-detail-contact">
                  {person(open.contact_title)}
                </Link>
                {running && (
                  <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 align-middle text-xs font-medium text-red-700" data-testid="call-detail-live">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-red-500" />
                    {live.ended || open.status === "completed" ? t("calls.live.processing") : t("calls.live.live")}
                  </span>
                )}
              </h2>
              <p className="text-sm text-slate-500">
                {[open.company_title, language(open.language), fmt.dayTime(open.created_at)].filter(Boolean).join(" · ")}
              </p>
            </div>
            <button onClick={() => setOpenId(null)} aria-label={t("common.close")} className="text-slate-400 hover:text-slate-700">
              <X className="h-5 w-5" />
            </button>
          </header>
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {running && !live.ended && open.status !== "completed" && open.channel !== "browser" && (
              <button onClick={endCall} className="rounded-md bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700" data-testid="call-detail-end">
                {t("calls.live.end")}
              </button>
            )}
            {!running && <CallSummary call={open} />}
            <LessonList lessons={open.used_lessons} title={t("calls.lessonsUsed", { n: open.used_lessons?.length || 0 })} />
            <Transcript lines={open.transcript?.length ? open.transcript : liveLines} applied={open.applied_lessons} themLabel={open.channel === "browser" ? t("calls.who.you") : open.channel === "rehearsal" ? t("calls.who.aiBuyer") : t("calls.who.them")} />
          </div>
        </aside>
      )}
    </div>
  );
}
