import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Headphones, Loader2, Phone, X } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { CHANNEL_LABEL, OUTCOME_LABEL, clock } from "../lib/callFeed";
import { CallSummary, LangTabs, LessonList, Transcript } from "../components/calls/CallParts";

const ICON = { phone: Phone, browser: Headphones, rehearsal: Bot };
const FILTERS = [
  ["all", "All"],
  ["phone", "Phone"],
  ["browser", "Browser"],
  ["rehearsal", "Rehearsals"],
];

function learnedCount(c) {
  const l = c.learned || {};
  return (l.created?.length || 0) + (l.strengthened?.length || 0) + (l.weakened?.length || 0);
}

// Every call: who, how, how long, how it went, what it used and taught. Click one to read it.
export default function Calls() {
  const [calls, setCalls] = useState(null);
  const [filter, setFilter] = useState("all");
  const [openId, setOpenId] = useState(null);
  const [lang, setLang] = useState("en");

  const load = () =>
    api
      .get("/calls")
      .then(({ data }) => setCalls(data.calls))
      .catch((e) => {
        toast.error(errMsg(e));
        setCalls([]);
      });

  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, []);

  const shown = useMemo(() => (calls || []).filter((c) => filter === "all" || c.channel === filter), [calls, filter]);
  const open = (calls || []).find((c) => c.id === openId);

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
            Calls <span className="text-xl font-medium text-slate-400">通话</span>
          </h1>
          <p className="mt-1 text-slate-600">Every call Bridge made: phone, browser practice and AI-buyer rehearsals, and what each one taught.</p>
        </div>
        <div className="flex gap-1 text-sm">
          {FILTERS.map(([k, label]) => (
            <button key={k} onClick={() => setFilter(k)} className={`rounded-full px-3 py-1 ${filter === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {shown.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          No calls yet. Open a contact in <Link to="/contacts" className="text-teal-700 hover:underline">Contacts</Link> and start a browser call or a rehearsal.
        </div>
      ) : (
        <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <table className="w-full text-sm" data-testid="calls-table">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Contact</th>
                <th className="px-4 py-3">Channel</th>
                <th className="px-4 py-3">When</th>
                <th className="px-4 py-3">Length</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">Lessons used / learned</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((c) => {
                const Icon = ICON[c.channel];
                return (
                  <tr key={c.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setOpenId(c.id)} data-testid="call-row">
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-900">{c.contact_title || "—"}</p>
                      <p className="text-xs text-slate-500">{c.company_title || ""}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      <span className="flex items-center gap-1.5">
                        <Icon className="h-3.5 w-3.5 text-teal-700" /> {CHANNEL_LABEL[c.channel]}
                      </span>
                      {c.channel === "phone" && c.test_mode && <span className="text-xs text-amber-700">test: rang your phone</span>}
                    </td>
                    <td className="px-4 py-3 text-slate-600">{new Date(c.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</td>
                    <td className="px-4 py-3 text-slate-600">{c.duration_s != null ? clock(c.duration_s) : "—"}</td>
                    <td className="px-4 py-3">
                      {c.outcome ? (
                        <span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs font-medium text-teal-800">{OUTCOME_LABEL[c.outcome] || c.outcome}</span>
                      ) : (
                        <span className="text-xs text-slate-400">{c.status.replace("_", " ")}</span>
                      )}
                      {c.processed_at == null && c.status === "completed" && <span className="ml-1 text-xs text-slate-400">summarising…</span>}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {(c.briefing_lesson_ids || []).length} / {learnedCount(c)}
                      {c.learned?.source === "practice" && <span className="ml-1 text-xs text-violet-700">practice</span>}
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
                {CHANNEL_LABEL[open.channel]}
                {open.persona && open.channel === "rehearsal" && ` · ${open.persona}`}
              </p>
              <h2 className="font-display text-xl font-semibold text-slate-900">{open.contact_title}</h2>
              <p className="text-sm text-slate-500">
                {[open.company_title, open.language, new Date(open.created_at).toLocaleString()].filter(Boolean).join(" · ")}
              </p>
            </div>
            <LangTabs lang={lang} setLang={setLang} />
            <button onClick={() => setOpenId(null)} aria-label="Close" className="text-slate-400 hover:text-slate-700">
              <X className="h-5 w-5" />
            </button>
          </header>
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            <CallSummary call={open} lang={lang} />
            <LessonList lessons={open.used_lessons} title={`Lessons it used (${open.used_lessons?.length || 0})`} />
            <Transcript lines={open.transcript || []} lang={lang} themLabel={open.channel === "browser" ? "You" : open.channel === "rehearsal" ? "AI buyer" : "Them"} />
          </div>
        </aside>
      )}
    </div>
  );
}
