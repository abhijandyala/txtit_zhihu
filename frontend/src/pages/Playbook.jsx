import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpen, Download, Loader2, MessageSquarePlus, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import GraphView from "../components/playbook/GraphView";
import NodePanel from "../components/playbook/NodePanel";
import LearningMoments from "../components/LearningMoments";
import AddConversationDialog from "../components/playbook/AddConversationDialog";
import BriefDialog from "../components/playbook/BriefDialog";
import { KIND, MOOD_COLOR, MOOD_GROUP, visualKind } from "../components/playbook/theme";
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
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>{t("playbook.seed.title")}</DialogTitle>
          <DialogDescription>{t("playbook.seed.desc")}</DialogDescription>
        </DialogHeader>
        <form onSubmit={run} className="flex gap-2">
          <Input value={value} onChange={(e) => setValue(e.target.value)} placeholder={t("playbook.seed.placeholder")} />
          <Button type="submit" disabled={busy} data-testid="seed-submit" className="bg-slate-900 text-white hover:bg-slate-800">
            {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} {busy ? t("playbook.seed.busy") : t("playbook.seed.add")}
          </Button>
        </form>
        {busy && <p className="text-xs text-slate-500">{t("playbook.seed.wait")}</p>}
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
      const name = /filename="([^"]+)"/.exec(res.headers["content-disposition"] || "")?.[1] || "bridge-playbook.zip";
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
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      </div>
    );

  // only "Your company" (always there once the profile exists): nothing learned yet, so show how to start
  const empty = !graph.nodes.some((n) => n.kind !== "you");

  return (
    <div className="flex h-screen flex-col" data-testid="page-playbook">
      <header className="border-b border-slate-200 bg-white px-6 py-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-display text-2xl font-bold text-slate-900">
            {t("playbook.title")}
          </h1>
          <span className="text-sm text-slate-500">
            {t("playbook.summary", { lessons: counts.rule + counts.win, conversations: counts.interaction, countries: counts.country })}
          </span>
          <div className="ml-auto flex flex-wrap gap-2">
            <Button variant="outline" onClick={exportVault} disabled={exporting || empty} data-testid="export-obsidian">
              {exporting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />} {t("playbook.export")}
            </Button>
            <Button variant="outline" onClick={() => setDialog("seed")} data-testid="open-seed">
              <BookOpen className="mr-2 h-4 w-4" /> {t("playbook.zhihuNotes")}
            </Button>
            <Button variant="outline" onClick={() => setDialog("brief")} data-testid="open-brief" disabled={empty}>
              <Sparkles className="mr-2 h-4 w-4" /> {t("playbook.briefMe")}
            </Button>
            <Button onClick={() => setDialog("add")} data-testid="open-add" className="bg-slate-900 text-white hover:bg-slate-800">
              <MessageSquarePlus className="mr-2 h-4 w-4" /> {t("playbook.addConversation")}
            </Button>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
          {ALL_KINDS.map((k) => (
            <button
              key={k}
              onClick={() => toggleKind(k)}
              data-testid={`filter-${k}`}
              className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 ${
                kinds.has(k) ? "border-slate-300 bg-white text-slate-700" : "border-transparent bg-slate-100 text-slate-400"
              }`}
            >
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: KIND[k].color, opacity: kinds.has(k) ? 1 : 0.35 }} />
              {t(`playbook.kind.${k}`)} {counts[k] > 0 && <span className="text-slate-400">{counts[k]}</span>}
            </button>
          ))}
          <span className="mx-1 h-4 w-px bg-slate-200" />
          <select value={country} onChange={(e) => setCountry(e.target.value)} data-testid="filter-by-country" className="rounded-md border border-slate-300 bg-white px-2 py-1">
            <option value="">{t("playbook.allCountries")}</option>
            {countries.map((c) => (
              <option key={c.id} value={c.id}>
                {pick(c.title, c.data?.zh)}
              </option>
            ))}
          </select>
          <select value={mood} onChange={(e) => setMood(e.target.value)} data-testid="filter-mood" className="rounded-md border border-slate-300 bg-white px-2 py-1">
            <option value="">{t("playbook.allMoods")}</option>
            <option value="positive">{t("playbook.filter.warm")}</option>
            <option value="neutral">{t("playbook.filter.neutral")}</option>
            <option value="negative">{t("playbook.filter.negative")}</option>
          </select>
          <span className="ml-auto flex items-center gap-3 text-slate-500">
            {t("playbook.legend.moodRing")}
            {Object.entries(MOOD_COLOR).map(([g, c]) => (
              <span key={g} className="flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-full border-2" style={{ borderColor: c }} /> {t(`playbook.moodGroup.${g}`)}
              </span>
            ))}
            · {t("playbook.legend.size")}
          </span>
        </div>
      </header>

      <div className="flex min-h-0 flex-1" data-testid="playbook-body">
        <div className="relative min-w-0 flex-1">
          {empty ? (
            <div className="flex h-full flex-col items-center justify-center gap-4 p-8 text-center">
              <h2 className="font-display text-xl font-semibold text-slate-900">{t("playbook.empty.title")}</h2>
              <p className="max-w-md text-sm text-slate-600">
                {t("playbook.empty.body")}
              </p>
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => setDialog("seed")} data-testid="empty-add-zhihu">
                  <BookOpen className="mr-2 h-4 w-4" /> {t("playbook.empty.addZhihu")}
                </Button>
                <Button onClick={() => setDialog("add")} className="bg-slate-900 text-white hover:bg-slate-800" data-testid="empty-add-conversation">
                  <MessageSquarePlus className="mr-2 h-4 w-4" /> {t("playbook.addConversation")}
                </Button>
              </div>
            </div>
          ) : (
            <GraphView data={visible} selectedId={selected} highlight={highlight} onSelect={setSelected} />
          )}
          {moments.length > 0 && showMoment && (
            <div className="absolute bottom-4 left-4 z-10 w-[min(420px,calc(100%-2rem))] shadow-md" data-testid="playbook-moment">
              <button onClick={() => setShowMoment(false)} aria-label={t("common.close")} className="absolute right-3 top-3 z-10 text-slate-400 hover:text-slate-700">
                ×
              </button>
              <LearningMoments moments={moments} compact />
            </div>
          )}
        </div>
        {selected && (
          <aside className="w-[360px] shrink-0 border-l border-slate-200 bg-white">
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
