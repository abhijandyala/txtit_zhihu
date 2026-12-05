import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ExternalLink, Loader2, Search } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import MatchCard from "../components/discover/MatchCard";
import BriefingModal from "../components/BriefingModal";
import { api, errMsg } from "../lib/api";

const EXAMPLES = [
  "LED distributors in Spain for small hotels",
  "Lighting importers in the UAE for hotel projects",
  "Electrical wholesalers in Brazil",
];
const POLL_MS = 2000;

function Progress({ job }) {
  const p = job.progress || {};
  const pct = Math.round(((p.step || 0) / (p.total || 6)) * 100);
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6" data-testid="discover-progress">
      <div className="flex items-center gap-3">
        <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
        <p className="font-medium text-slate-900">{p.text || "Starting"}…</p>
        <span className="ml-auto text-sm text-slate-400">
          step {p.step || 0} of {p.total || 6}
        </span>
      </div>
      <div className="mt-4 h-2 rounded-full bg-slate-100">
        <div className="h-2 rounded-full bg-teal-600 transition-all duration-700" style={{ width: `${Math.max(pct, 4)}%` }} />
      </div>
      <p className="mt-3 text-sm text-slate-500">
        Searching the web, reading each company's website and asking Zhihu. The first search for a goal takes 1–3 minutes.
      </p>
    </div>
  );
}

function Lens({ lens }) {
  if (!lens) return null;
  return (
    <section className="rounded-2xl border border-blue-100 bg-blue-50/50 p-5" data-testid="zhihu-lens">
      <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">
        Chinese exporters on Zhihu · 知乎出海经验 · {lens.country_zh} {lens.product_zh}
      </p>
      <p className="mt-2 text-sm font-medium text-slate-900">{lens.headline}</p>
      <ul className="mt-3 space-y-2.5">
        {lens.points.map((pt, i) => (
          <li key={i} className="text-sm">
            <p className="text-slate-800">• {pt.text}</p>
            <p className="ml-3 text-slate-500">{pt.zh}</p>
            <p className="ml-3 flex flex-wrap gap-x-3">
              {pt.links.map((l) => (
                <a key={l.url} href={l.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-xs text-blue-700 hover:underline">
                  {l.source === "zhihu" ? "知乎" : "web"}: {l.title.slice(0, 28)}
                  <ExternalLink className="h-3 w-3" />
                </a>
              ))}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Discover() {
  const [params, setParams] = useSearchParams();
  const jobId = params.get("id");
  const [goal, setGoal] = useState("");
  const [history, setHistory] = useState([]);
  const [job, setJob] = useState(null);
  const [starting, setStarting] = useState(false);
  const [busy, setBusy] = useState({}); // candidate index -> "save" | "brief"
  const [briefFor, setBriefFor] = useState(null);
  const timer = useRef(null);

  const loadHistory = useCallback(async () => {
    try {
      const { data } = await api.get("/discover");
      setHistory(data.discoveries);
      return data.discoveries;
    } catch (e) {
      toast.error(errMsg(e));
      return [];
    }
  }, []);

  // Open the job in the URL, or the latest one.
  useEffect(() => {
    loadHistory().then((list) => {
      if (!jobId && list.length) setParams({ id: list[0].id }, { replace: true });
    });
  }, [loadHistory, jobId, setParams]);

  useEffect(() => {
    clearTimeout(timer.current);
    if (!jobId) return setJob(null);
    let live = true;
    const poll = async () => {
      try {
        const { data } = await api.get(`/discover/${jobId}`);
        if (!live) return;
        setJob(data);
        setGoal((g) => g || data.goal);
        if (data.status === "running") timer.current = setTimeout(poll, POLL_MS);
        else loadHistory();
      } catch (e) {
        if (live) toast.error(errMsg(e));
      }
    };
    poll();
    return () => {
      live = false;
      clearTimeout(timer.current);
    };
  }, [jobId, loadHistory]);

  const start = async (text) => {
    const g = (text ?? goal).trim();
    if (!g) return;
    setGoal(g);
    setStarting(true);
    try {
      const { data } = await api.post("/discover", { goal: g });
      setJob(null);
      setParams({ id: data.id });
      loadHistory();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setStarting(false);
    }
  };

  const save = async (i) => {
    const { data } = await api.post(`/discover/${jobId}/save`, { candidate_index: i });
    setJob((j) => {
      const candidates = [...j.result.candidates];
      candidates[i] = { ...candidates[i], saved: { company_id: data.company_id, contact_id: data.contact_id } };
      return { ...j, result: { ...j.result, candidates } };
    });
    return data;
  };

  const act = async (i, kind) => {
    setBusy((b) => ({ ...b, [i]: kind }));
    try {
      const existing = job.result.candidates[i].saved;
      const saved = existing || (await save(i));
      if (kind === "save") toast.success(`${job.result.candidates[i].name} saved to your playbook`);
      if (kind === "brief") setBriefFor(saved.contact_id);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy((b) => ({ ...b, [i]: undefined }));
    }
  };

  const running = job?.status === "running";
  const result = job?.status === "done" ? job.result : null;

  return (
    <div className="flex min-h-screen" data-testid="page-discover">
      <aside className="hidden w-60 shrink-0 border-r border-slate-200 bg-white p-4 lg:block">
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Past searches</p>
        {history.length === 0 && <p className="text-sm text-slate-400">None yet.</p>}
        <ul className="space-y-1">
          {history.map((h) => (
            <li key={h.id}>
              <button
                onClick={() => setParams({ id: h.id })}
                className={`w-full rounded-lg px-2.5 py-2 text-left text-sm ${h.id === jobId ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"}`}
              >
                <span className="line-clamp-2">{h.goal}</span>
                <span className={`text-xs ${h.id === jobId ? "text-slate-300" : "text-slate-400"}`}>
                  {h.status === "done" ? `${h.matches} matches` : h.status === "running" ? "running…" : "failed"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <div className="mx-auto w-full max-w-4xl space-y-6 px-8 py-8">
        <header>
          <h1 className="font-display text-3xl font-bold text-slate-900">
            Discover <span className="text-xl font-medium text-slate-400">发现</span>
          </h1>
          <p className="mt-1 text-slate-600">Describe who you want to reach. Bridge finds real companies, explains why each fits, and shows how to reach them.</p>
        </header>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            start();
          }}
          className="flex gap-2"
        >
          <Input
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="LED distributors in Spain for small hotels"
            className="h-11 text-base"
            data-testid="goal-input"
          />
          <Button type="submit" disabled={starting || running || goal.trim().length < 6} className="h-11 bg-slate-900 px-5 text-white hover:bg-slate-800" data-testid="goal-submit">
            {starting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Search className="mr-2 h-4 w-4" />} Find
          </Button>
        </form>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              disabled={running || starting}
              onClick={() => start(ex)}
              className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {ex}
            </button>
          ))}
        </div>

        {running && <Progress job={job} />}
        {job?.status === "failed" && (
          <p className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{job.error || "This search failed."} Try again.</p>
        )}

        {result && (
          <>
            <Lens lens={result.lens} />
            <div className="flex items-baseline justify-between">
              <h2 className="font-display text-xl font-semibold text-slate-900">
                {result.candidates.length} matches in {result.country}
              </h2>
              <span className="text-sm text-slate-500">Best fit first · every reason links to its source</span>
            </div>
            <div className="space-y-4">
              {result.candidates.map((m, i) => (
                <MatchCard key={m.domain} match={m} rank={i} busy={busy[i]} onSave={() => act(i, "save")} onBrief={() => act(i, "brief")} />
              ))}
            </div>
          </>
        )}

        {!job && history.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
            Try one of the examples above. Results use your company profile from Settings.
          </div>
        )}
      </div>

      <BriefingModal contactId={briefFor} goal={job?.goal || ""} onClose={() => setBriefFor(null)} />
    </div>
  );
}
