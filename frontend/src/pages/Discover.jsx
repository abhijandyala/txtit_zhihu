import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ExternalLink, Loader2, Search } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import MatchCard from "../components/discover/MatchCard";
import BriefingModal from "../components/BriefingModal";
import { api, errMsg } from "../lib/api";
import { useT } from "../i18n";
import GettingStarted from "../components/GettingStarted";
import "../components/landing/landing.css";

// The search runs on the English wording (cached results match it); the button shows the app language.
const EXAMPLES = [
  ["LED distributors in Spain for small hotels", "discover.example.spain"],
  ["Lighting importers in the UAE for hotel projects", "discover.example.uae"],
  ["Electrical wholesalers in Brazil", "discover.example.brazil"],
];
const POLL_MS = 2000;

function Progress({ job }) {
  const { t, pick } = useT();
  const p = job.progress || {};
  const pct = Math.round(((p.step || 0) / (p.total || 6)) * 100);
  return (
    <div className="rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="discover-progress">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-body" strokeWidth={1.75} />
        <p className="min-w-0 flex-1 text-[15px] font-medium text-ink">{pick(p.text, p.text_zh) || t("discover.starting")}…</p>
        <span className="text-[13px] tabular-nums text-body">
          {t("discover.stepOf", { step: p.step || 0, total: p.total || 6 })}
        </span>
      </div>
      <div className="mt-5 h-[3px] overflow-hidden rounded-full bg-hairline">
        <div className="h-full rounded-full bg-ink transition-[width] duration-700 ease-out" style={{ width: `${Math.max(pct, 4)}%` }} />
      </div>
      <p className="mt-4 text-[13px] leading-relaxed text-body">
        {t("discover.progressHint")}
      </p>
    </div>
  );
}

// The signature panel: what Chinese exporters say on Zhihu about this market, every point cited.
function Lens({ lens }) {
  const { t, pick } = useT();
  if (!lens) return null;
  return (
    <section className="rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="zhihu-lens">
      <p className="text-[13px] leading-snug text-body">
        {t("discover.lensTitle")} · {pick(lens.country, lens.country_zh)} {pick(lens.product, lens.product_zh)}
      </p>
      <p className="mt-3 text-[18px] font-medium leading-snug tracking-[-0.01em] text-ink">{pick(lens.headline, lens.headline_zh)}</p>
      <ul className="mt-5 divide-y divide-hairline border-t border-hairline">
        {lens.points.map((pt, i) => (
          <li key={i} className="flex gap-4 py-4 last:pb-0">
            <span className="w-5 shrink-0 pt-px text-[14px] tabular-nums text-slate-400">{i + 1}</span>
            <div className="min-w-0 flex-1">
              <p className="text-[15px] leading-relaxed text-ink">{pick(pt.text, pt.zh)}</p>
              <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1.5">
                {pt.links.map((l) => (
                  <a
                    key={l.url}
                    href={l.url}
                    target="_blank"
                    rel="noreferrer"
                    className="group inline-flex min-w-0 max-w-full items-center gap-1.5 text-[13px] text-body hover:text-ink"
                  >
                    <span className="shrink-0 text-[12px] font-medium text-body">{l.source === "zhihu" ? t("discover.zhihu") : t("discover.web")}</span>
                    <span className="truncate underline decoration-hairline underline-offset-4 group-hover:decoration-ink">{l.title.slice(0, 28)}</span>
                    <ExternalLink className="h-3 w-3 shrink-0" strokeWidth={1.75} />
                  </a>
                ))}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Discover() {
  const { t, lang, pick, country } = useT();
  const [params, setParams] = useSearchParams();
  const jobId = params.get("id");
  const [goal, setGoal] = useState("");
  const [history, setHistory] = useState(null); // null while loading
  const [historyErr, setHistoryErr] = useState(null);
  const [job, setJob] = useState(null);
  const [starting, setStarting] = useState(false);
  const [busy, setBusy] = useState({}); // candidate index -> "save" | "brief"
  const [briefFor, setBriefFor] = useState(null);
  const timer = useRef(null);
  const [noProfile, setNoProfile] = useState(false);
  useEffect(() => {
    api.get("/profile").then(({ data }) => setNoProfile(!data.company_name)).catch(() => {});
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      const { data } = await api.get("/discover");
      setHistory(data.discoveries);
      setHistoryErr(null);
      return data.discoveries;
    } catch (e) {
      setHistoryErr(errMsg(e));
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
        const { data } = await api.get(`/discover/${jobId}`, { params: { lang } });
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
  }, [jobId, loadHistory, lang]);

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
      if (kind === "save") toast.success(t("discover.saved", { name: job.result.candidates[i].name }));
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
      <aside className="hidden w-60 shrink-0 border-r border-hairline bg-white lg:block">
        <div className="sticky top-0 max-h-screen overflow-y-auto px-3 py-6">
          <p className="mb-2 px-3 text-[13px] font-medium text-body">{t("discover.past")}</p>
          {history === null && !historyErr && <Loader2 className="ml-3 h-4 w-4 animate-spin text-body" strokeWidth={1.75} />}
          {historyErr && (
            <p className="px-3 text-[13px] text-red-600" role="alert" data-testid="history-error">
              {t("common.loadFailed")} <button onClick={loadHistory} className="underline underline-offset-4">{t("common.retry")}</button>
            </p>
          )}
          {history?.length === 0 && <p className="px-3 text-[13px] text-body">{t("discover.none")}</p>}
          <ul className="space-y-1">
            {(history || []).map((h) => (
              <li key={h.id}>
                <button
                  onClick={() => setParams({ id: h.id })}
                  className={`w-full rounded-lg px-3 py-2.5 text-left text-[14px] leading-snug transition-colors ${h.id === jobId ? "bg-fill text-ink" : "text-body hover:bg-fill hover:text-ink"}`}
                >
                  <span className="line-clamp-2">{h.goal}</span>
                  <span className="mt-1 flex items-center gap-1.5 text-[12px] text-slate-500">
                    {h.status === "running" && <Loader2 className="h-3 w-3 shrink-0 animate-spin" strokeWidth={2} aria-hidden="true" />}
                    {h.status === "done" ? t("discover.matchesCount", { n: h.matches }) : h.status === "running" ? t("discover.running") : t("discover.failedShort")}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </aside>

      <div className="w-full min-w-0 space-y-6 px-4 py-8 sm:px-5 sm:py-8 lg:px-6">
        <header>
          <h1 className="break-words text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink sm:text-[40px]">
            {t("discover.title")}
          </h1>
        </header>

        {noProfile && <GettingStarted setup={{ profile: false, contacts: 0, emails: 0, calls: 0 }} />}

        <div className="space-y-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              start();
            }}
            className="flex gap-2"
          >
            <Input
              value={goal}
              maxLength={300}
              onChange={(e) => setGoal(e.target.value)}
              placeholder={t("discover.placeholder")}
              className="h-12 rounded-lg border-hairline bg-white px-4 text-[15px] shadow-none placeholder:text-body/60 focus-visible:border-ink focus-visible:ring-0 md:text-[15px]"
              data-testid="goal-input"
            />
            <Button
              type="submit"
              disabled={starting || running || goal.trim().length < 6}
              className="h-12 shrink-0 rounded-lg bg-seal px-5 text-[15px] font-medium text-white shadow-none hover:bg-seal-deep focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2 sm:px-6"
              data-testid="goal-submit"
            >
              {starting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" strokeWidth={1.75} />} {t("discover.find")}
            </Button>
          </form>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map(([ex, key]) => (
              <button
                key={t(key)}
                type="button"
                disabled={running || starting}
                onClick={() => start(ex)}
                className="max-w-full truncate rounded-full border border-hairline bg-white px-3 py-1.5 text-[13px] text-body transition-colors hover:border-ink/25 hover:text-ink disabled:opacity-50"
              >
                {t(key)}
              </button>
            ))}
          </div>
        </div>

        {running && <Progress job={job} />}
        {job?.status === "failed" && (
          <p className="rounded-panel border border-red-200 bg-white p-5 text-[14px] text-red-700">{pick(job.error, job.progress?.error_zh) || t("discover.searchFailed")} {t("discover.tryAgain")}</p>
        )}

        {result && (
          <>
            <Lens lens={result.lens} />
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-hairline pb-3 pt-2">
              <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">
                {t("discover.matchesIn", { n: result.candidates.length, country: country(result.country) })}
              </h2>
              <span className="text-[13px] text-body">{t("discover.bestFirst")}</span>
            </div>
            <div className="space-y-4">
              {result.candidates.map((m, i) => (
                <MatchCard key={m.domain} match={m} rank={i} busy={busy[i]} onSave={() => act(i, "save")} onBrief={() => act(i, "brief")} />
              ))}
            </div>
          </>
        )}

        {!job && history?.length === 0 && (
          <div className="rounded-panel border border-dashed border-hairline bg-white p-8 text-center text-[14px] text-body sm:p-10">
            {t("discover.empty")}
          </div>
        )}
      </div>

      <BriefingModal contactId={briefFor} goal={job?.goal || ""} onClose={() => setBriefFor(null)} />
    </div>
  );
}
