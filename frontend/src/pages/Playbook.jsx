import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpen, Download, Loader2, MessageSquarePlus, FileText, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import GraphView from "../components/playbook/GraphView";
import NodePanel from "../components/playbook/NodePanel";
import LearningMoments from "../components/LearningMoments";
import AddConversationDialog from "../components/playbook/AddConversationDialog";
import BriefDialog from "../components/playbook/BriefDialog";
import { KIND, MOOD_COLOR, MOOD_GROUP, UI, swatchStyle, visualKind } from "../components/playbook/theme";
import "../components/landing/landing.css";
import { api, errMsg } from "../lib/api";
import { useT } from "../i18n";
import LoadError from "../components/LoadError";

const ALL_KINDS = Object.keys(KIND);
const STARTER_COUNTRIES = ["Japan", "Spain", "United Arab Emirates", "Brazil"];
const HIGHLIGHT_MS = 9000;

// Which nodes belong to one country: the country, its companies and contacts, their conversations and lessons.
function countrySubgraph(countryId, links) {
  const into = (kind, dsts) => new Set(links.filter((l) => l.kind === kind && dsts.has(l.dst)).map((l) => l.src));
  const ents = new Set([countryId, ...into("in_country", new Set([countryId]))]);
  into("works_at", ents).forEach((id) => ents.add(id));
  const inter = into("about", ents);
  const keep = new Set([...ents, ...inter, ...into("applies_to", ents), ...into("sells_to", new Set([countryId]))]);
  links.forEach((l) => {
    if (inter.has(l.src) && ["taught", "confirms", "contradicts"].includes(l.kind)) keep.add(l.dst);
  });
  return keep;
}

function SeedDialog({ open, onOpenChange, onSeeded }) {
  const { t } = useT();
  const [value, setValue] = useState(STARTER_COUNTRIES.join(", "));
  const [busy, setBusy] = useState(false);
  const run = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const countries = value.split(",").map((s) => s.trim()).filter(Boolean);
      const { data } = await api.post("/playbook/seed-countries", { countries });
      onSeeded(data.results);
      onOpenChange(false);
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => !busy && onOpenChange(o)}>
      <DialogContent className={`max-w-lg ${UI.dialog}`}>
        <DialogHeader className={UI.dialogHeader}>
          <DialogTitle className={UI.dialogTitle}>{t("playbook.seed.title")}</DialogTitle>
          <DialogDescription className={UI.dialogDesc}>{t("playbook.seed.desc")}</DialogDescription>
        </DialogHeader>
        <form onSubmit={run} className="flex flex-col gap-2 sm:flex-row">
          <Input value={value} onChange={(e) => setValue(e.target.value)} placeholder={t("playbook.seed.placeholder")} className={UI.input} />
          <Button type="submit" disabled={busy} data-testid="seed-submit" className={`${UI.primary} h-10 shrink-0 sm:h-10`}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" />} {busy ? t("playbook.seed.busy") : t("playbook.seed.add")}
          </Button>
        </form>
        {busy && <p className="text-[13px] text-body">{t("playbook.seed.wait")}</p>}
      </DialogContent>
    </Dialog>
  );
}

export default function Playbook() {
  const { t, pick } = useT();
  const [graph, setGraph] = useState(null);
  const [moments, setMoments] = useState([]);
  const [showMoment, setShowMoment] = useState(true);
  const [version, setVersion] = useState(0); // bumps on every reload so open notes refresh
  const [selected, setSelected] = useState(null);
  const [highlight, setHighlight] = useState(new Set());
  const [kinds, setKinds] = useState(new Set(ALL_KINDS));
  const [country, setCountry] = useState("");
  const [mood, setMood] = useState("");
  const [dialog, setDialogState] = useState(null);
  const opener = useRef(null); // the button that opened a dialog gets focus back when it closes
  const setDialog = (d) => {
    if (d) opener.current = document.activeElement;
    else setTimeout(() => opener.current?.focus?.(), 0);
    setDialogState(d);
  };
  const timer = useRef(null);
  const [params, setParams] = useSearchParams();

  const [loadErr, setLoadErr] = useState(null);
  const load = useCallback(async () => {
    setLoadErr(null);
    try {
      const { data } = await api.get("/playbook/graph");
      setGraph(data);
      api.get("/playbook/moments", { params: { limit: 1 } }).then(({ data: m }) => setMoments(m.moments)).catch(() => {});
      setVersion((v) => v + 1);
    } catch (e) {
      setLoadErr(errMsg(e));
    }
  }, []);

  useEffect(() => {
    load();
    return () => clearTimeout(timer.current);
  }, [load]);

  const [exporting, setExporting] = useState(false);
  const exportVault = async () => {
    setExporting(true);
    try {
      const res = await api.get("/playbook/export", { responseType: "blob" });
      const name = /filename="([^"]+)"/.exec(res.headers["content-disposition"] || "")?.[1] || "txtit-playbook.zip";
      const url = URL.createObjectURL(res.data);
      const a = Object.assign(document.createElement("a"), { href: url, download: name });
      a.click();
      URL.revokeObjectURL(url);
      toast.success(t("playbook.exported"));
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setExporting(false);
    }
  };

  const glow = (ids) => {
    setHighlight(new Set(ids));
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setHighlight(new Set()), HIGHLIGHT_MS);
  };

  // ?glow=id1,id2 (e.g. from "Taught the playbook 2 lessons") lights those lessons up once loaded.
  useEffect(() => {
    const ids = params.get("glow");
    if (graph && ids) {
      glow(ids.split(","));
      setSelected(ids.split(",")[0]);
      setParams({}, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [graph, params]);  // also when a link on this page sets ?glow=

  const visible = useMemo(() => {
    if (!graph) return { nodes: [], links: [] };
    const inCountry = country ? countrySubgraph(country, graph.links) : null;
    const nodes = graph.nodes.filter((n) => {
      if (!kinds.has(visualKind(n))) return false;
      if (inCountry && !inCountry.has(n.id)) return false;
      if (mood && (n.kind === "lesson" || n.kind === "interaction") && MOOD_GROUP[n.mood] !== mood) return false;
      return true;
    });
    const ids = new Set(nodes.map((n) => n.id));
    return { nodes, links: graph.links.filter((l) => ids.has(l.src) && ids.has(l.dst)) };
  }, [graph, kinds, country, mood]);

  const counts = useMemo(() => {
    const c = Object.fromEntries(ALL_KINDS.map((k) => [k, 0]));
    (graph?.nodes || []).forEach((n) => (c[visualKind(n)] += 1));
    return c;
  }, [graph]);

  const countries = (graph?.nodes || []).filter((n) => n.kind === "country");
  const contacts = (graph?.nodes || []).filter((n) => n.kind === "contact");
  const toggleKind = (k) =>
    setKinds((s) => {
      const next = new Set(s);
      next.has(k) ? next.delete(k) : next.add(k);
      return next;
    });

  if (loadErr && !graph) return <LoadError error={loadErr} onRetry={load} />;
  if (!graph)
    return (
      <div className="flex h-screen items-center justify-center bg-white">
        <Loader2 className="h-5 w-5 animate-spin text-body" strokeWidth={1.75} />
      </div>
    );

  // only "Your company" (always there once the profile exists): nothing learned yet, so show how to start
  const empty = !graph.nodes.some((n) => n.kind !== "you");
  const quietSelect =
    "h-8 max-w-[11rem] cursor-pointer rounded-md border border-hairline bg-white px-2 text-[13px] text-ink outline-none transition-colors hover:border-[#D3D7DC] focus-visible:border-ink";

  return (
    <div className="flex h-[calc(100dvh-56px)] flex-col bg-white md:h-screen" data-testid="page-playbook">
      <header className="border-b border-hairline bg-white px-4 pb-3 pt-5 sm:px-5 sm:pb-4 sm:pt-6 lg:px-6">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
          <div className="min-w-0">
            <h1 className="break-words text-[32px] font-medium leading-[1.1] tracking-[-0.02em] text-ink sm:text-[40px]">{t("playbook.title")}</h1>
            <p className="mt-1.5 text-[15px] tabular-nums text-body">
              {t("playbook.summary", { lessons: counts.rule + counts.win, conversations: counts.interaction, countries: counts.country })}
            </p>
          </div>
          <div className="flex flex-wrap gap-2 xl:justify-end">
            <Button variant="outline" onClick={exportVault} disabled={exporting || empty} data-testid="export-obsidian" className={UI.secondary}>
              {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download {...UI.icon} />} {t("playbook.export")}
            </Button>
            <Button variant="outline" onClick={() => setDialog("seed")} data-testid="open-seed" className={UI.secondary}>
              <BookOpen {...UI.icon} /> {t("playbook.zhihuNotes")}
            </Button>
            <Button variant="outline" onClick={() => setDialog("brief")} data-testid="open-brief" disabled={empty} className={UI.secondary}>
              <FileText {...UI.icon} /> {t("playbook.briefMe")}
            </Button>
            <Button onClick={() => setDialog("add")} data-testid="open-add" className={UI.primary}>
              <MessageSquarePlus {...UI.icon} /> {t("playbook.addConversation")}
            </Button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-2 sm:mt-5">
          <div className="-mx-1 max-w-full overflow-x-auto px-1 [scrollbar-width:none]">
            <div className="inline-flex items-center gap-0.5 rounded-lg border border-hairline bg-white p-0.5" role="group" aria-label={t("playbook.title")}>
              {ALL_KINDS.map((k) => {
                const on = kinds.has(k);
                return (
                  <button
                    key={k}
                    onClick={() => toggleKind(k)}
                    data-testid={`filter-${k}`}
                    aria-pressed={on}
                    className={`flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1 text-[13px] transition-colors ${
                      on ? "bg-[#F1F2F4] text-ink" : "text-[rgb(160,166,174)] hover:text-body"
                    }`}
                  >
                    <span className="h-2 w-2 shrink-0 rounded-full" style={swatchStyle(k, on)} />
                    {t(`playbook.kind.${k}`)}{" "}
                    {counts[k] > 0 && <span className={`lp-mono text-[11px] tabular-nums ${on ? "text-[rgb(99,109,122)]" : ""}`}>{counts[k]}</span>}
                  </button>
                );
              })}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <select value={country} onChange={(e) => setCountry(e.target.value)} data-testid="filter-by-country" className={quietSelect}>
              <option value="">{t("playbook.allCountries")}</option>
              {countries.map((c) => (
                <option key={c.id} value={c.id}>
                  {pick(c.title, c.data?.zh)}
                </option>
              ))}
            </select>
            <select value={mood} onChange={(e) => setMood(e.target.value)} data-testid="filter-mood" className={quietSelect}>
              <option value="">{t("playbook.allMoods")}</option>
              <option value="positive">{t("playbook.filter.warm")}</option>
              <option value="neutral">{t("playbook.filter.neutral")}</option>
              <option value="negative">{t("playbook.filter.negative")}</option>
            </select>
          </div>
          <span className="hidden flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-[rgb(99,109,122)] sm:flex xl:ml-auto">
            {t("playbook.legend.moodRing")}
            {Object.entries(MOOD_COLOR).map(([g, c]) => (
              <span key={g} className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full border-[1.5px] bg-white" style={{ borderColor: c }} /> {t(`playbook.moodGroup.${g}`)}
              </span>
            ))}
            <span className="text-[#A3A9B1]">·</span> {t("playbook.legend.size")}
          </span>
        </div>
      </header>

      <div className="relative flex min-h-0 flex-1" data-testid="playbook-body">
        <div className="relative min-w-0 flex-1">
          {empty ? (
            <div className="flex h-full items-center justify-center bg-[#FAFAFA] p-4 sm:p-8">
              <div className="w-full max-w-lg rounded-panel border border-hairline bg-white p-6 text-center sm:p-8">
                <h2 className="text-[24px] font-medium leading-tight tracking-[-0.02em] text-ink">{t("playbook.empty.title")}</h2>
                <p className="mx-auto mt-3 max-w-md text-[15px] leading-relaxed text-body">{t("playbook.empty.body")}</p>
                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  <Button variant="outline" onClick={() => setDialog("seed")} data-testid="empty-add-zhihu" className={UI.secondary}>
                    <BookOpen {...UI.icon} /> {t("playbook.empty.addZhihu")}
                  </Button>
                  <Button onClick={() => setDialog("add")} className={UI.primary} data-testid="empty-add-conversation">
                    <MessageSquarePlus {...UI.icon} /> {t("playbook.addConversation")}
                  </Button>
                </div>
              </div>
            </div>
          ) : (
            <GraphView data={visible} selectedId={selected} highlight={highlight} onSelect={setSelected} />
          )}
          {moments.length > 0 && showMoment && (
            <div
              className="absolute bottom-4 left-4 z-10 w-[min(420px,calc(100%-2rem))] rounded-xl shadow-[0_8px_24px_-12px_rgba(39,41,45,0.18)]"
              data-testid="playbook-moment"
            >
              <button
                onClick={() => setShowMoment(false)}
                aria-label={t("common.close")}
                className="absolute right-2.5 top-2.5 z-10 rounded-md p-1 text-[rgb(160,166,174)] transition-colors hover:bg-fill hover:text-ink"
              >
                <X className="h-3.5 w-3.5" strokeWidth={1.75} />
              </button>
              <LearningMoments moments={moments} compact />
            </div>
          )}
        </div>
        {selected && (
          <aside className="absolute inset-0 z-20 bg-white md:static md:z-auto md:w-[380px] md:shrink-0 md:border-l md:border-hairline">
            <NodePanel nodeId={selected} version={version} onSelect={setSelected} onClose={() => setSelected(null)} onChanged={load} />
          </aside>
        )}
      </div>

      <AddConversationDialog
        open={dialog === "add"}
        onOpenChange={(o) => setDialog(o ? "add" : null)}
        onLearned={async (r) => {
          await load();
          glow([...r.created, ...r.strengthened, ...r.weakened].map((l) => l.id).concat(r.interaction_id));
          setSelected(r.strengthened[0]?.id || r.created[0]?.id || r.interaction_id);
        }}
      />
      <BriefDialog
        open={dialog === "brief"}
        onOpenChange={(o) => setDialog(o ? "brief" : null)}
        contacts={contacts}
        onBriefed={async (b) => {
          await load();
          glow(b.lesson_ids);
        }}
      />
      <SeedDialog
        open={dialog === "seed"}
        onOpenChange={(o) => setDialog(o ? "seed" : null)}
        onSeeded={async (results) => {
          await load();
          const ids = results.flatMap((r) => [...(r.created || []), ...(r.strengthened || [])].map((l) => l.id));
          glow(ids);
          const failed = results.filter((r) => r.error);
          toast.success(failed.length ? t("playbook.seededFailed", { n: ids.length, failed: failed.length }) : t("playbook.seeded", { n: ids.length }));
        }}
      />
    </div>
  );
}
