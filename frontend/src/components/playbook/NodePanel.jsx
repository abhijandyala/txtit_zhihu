import { useEffect, useState } from "react";
import { AlertTriangle, ExternalLink, Loader2, Wand2, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { KIND, moodColor, visualKind, nodeTitle } from "./theme";

const Badge = ({ color, children }) => (
  <span className="rounded-md px-2 py-0.5 text-xs font-medium" style={{ background: `${color}22`, color }}>
    {children}
  </span>
);

// The note for one dot: what it is, why we know it, and what it connects to.
// "This lesson reads like a one-off to-do": suggest a reusable version, and save it only when the owner accepts.
function RewriteAsAdvice({ node, reason, onDone }) {
  const { t, lang } = useT();
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(null);
  const suggest = async () => {
    setBusy("suggest");
    try {
      const { data } = await api.post(`/playbook/nodes/${node.id}/rewrite`);
      setS(data);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };
  const accept = async () => {
    setBusy("accept");
    try {
      await api.post(`/playbook/nodes/${node.id}/rewrite/accept`, { text: s.text, zh: s.zh });
      toast.success(t("playbook.todo.saved"));
      onDone?.();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };
  return (
    <section className="rounded-lg border border-amber-200 bg-amber-50 p-3" data-testid="todo-flag">
      <p className="flex items-start gap-1.5 text-sm text-amber-900">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <span>{t("playbook.todo.flag", { reason: t(reason.startsWith("it names an email") ? "playbook.todo.email" : "playbook.todo.names", { name: reason.replace(/^it names /, "") }) })}</span>
      </p>
      {!s ? (
        <Button size="sm" variant="outline" className="mt-2" disabled={!!busy} onClick={suggest} data-testid="rewrite-advice">
          {busy === "suggest" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Wand2 className="mr-1.5 h-3.5 w-3.5" />} {t("playbook.todo.rewrite")}
        </Button>
      ) : (
        <div className="mt-2 space-y-2" data-testid="rewrite-suggestion">
          <p className="text-xs font-semibold uppercase tracking-wide text-amber-800">{t("playbook.todo.suggestion")}</p>
          <p className="rounded bg-white p-2 text-sm text-slate-800">{lang === "zh" && s.zh ? s.zh : s.text}</p>
          <p className="text-xs text-slate-500">{lang === "zh" ? s.text : s.zh}</p>
          <p className="text-xs text-amber-800">{s.why}</p>
          <div className="flex gap-2">
            <Button size="sm" className="bg-slate-900 text-white hover:bg-slate-800" disabled={!!busy} onClick={accept} data-testid="rewrite-accept">
              {busy === "accept" && <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />} {t("playbook.todo.accept")}
            </Button>
            <Button size="sm" variant="ghost" disabled={!!busy} onClick={() => setS(null)}>
              {t("common.cancel")}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

// A lesson's story: taught by -> confirmed by -> used in (applied, with the agent's line), oldest first.
function Timeline({ events, onSelect }) {
  const { t, pick, fmt } = useT();
  if (!events?.length) return null;
  const COLOR = { taught: "#7C3AED", confirmed: "#16A34A", contradicted: "#DC2626", used: "#0F766E", noted: "#94A3B8" };
  const where = (e) => e.company || e.contact || "";
  const label = (e) => {
    if (e.type === "taught" && e.source === "zhihu") return t("playbook.tl.zhihu");
    if (e.type === "used") return t(e.kind === "email" ? "playbook.tl.usedEmail" : "playbook.tl.usedCall", { who: where(e) });
    const how = e.channel === "rehearsal" || e.channel === "browser" ? t("playbook.tl.practiceCall") : e.channel === "email" ? t("playbook.tl.email") : t("playbook.tl.call");
    return t(`playbook.tl.${e.type}`, { how, who: where(e) });
  };
  return (
    <section data-testid="lesson-timeline">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("playbook.tl.title")}</h3>
      <ol className="relative space-y-3 border-l border-slate-200 pl-4">
        {events.map((e, i) => (
          <li key={i} className="relative" data-testid={`tl-${e.type}`}>
            <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full ring-2 ring-white" style={{ background: COLOR[e.type] || "#94A3B8" }} />
            <p className="text-xs text-slate-400">{fmt.dayTime(e.at)}</p>
            <p className="text-sm font-medium text-slate-800">
              {e.interaction_id && e.type !== "used" ? (
                <button onClick={() => onSelect(e.interaction_id)} className="text-left hover:underline">
                  {label(e)}
                </button>
              ) : (
                label(e)
              )}
              {e.type === "used" && e.applied === true && e.kind === "call" && (
                <span className="ml-1.5 rounded bg-teal-100 px-1.5 text-[10px] font-medium text-teal-800">{t("playbook.tl.applied")}</span>
              )}
              {e.type === "used" && e.applied === false && (
                <span className="ml-1.5 rounded bg-slate-100 px-1.5 text-[10px] text-slate-500">{t("playbook.tl.notApplied")}</span>
              )}
            </p>
            {e.type === "used" && e.applied && (e.quote_en || e.quote) ? (
              <p className="mt-0.5 text-xs text-slate-600">“{pick(e.quote_en, e.quote_zh) || e.quote}”</p>
            ) : e.type === "taught" && e.source === "zhihu" ? (
              e.links?.[0] && (
                <a href={e.links[0].url} target="_blank" rel="noreferrer" className="mt-0.5 block text-xs text-sky-700 hover:underline">
                  {e.links[0].title}
                </a>
              )
            ) : (
              e.quote && e.type !== "used" && <p className="mt-0.5 text-xs text-slate-500">{pick(e.quote, e.quote_zh)}</p>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

export default function NodePanel({ nodeId, version, onSelect, onClose, onChanged }) {
  const { t, lang, pick, person } = useT();
  const [state, setState] = useState({ loading: true });

  useEffect(() => {
    let live = true;
    setState({ loading: true });
    api
      .get(`/playbook/nodes/${nodeId}`)
      .then(({ data }) => live && setState({ data }))
      .catch((e) => live && setState({ error: errMsg(e) }));
    return () => {
      live = false;
    };
  }, [nodeId, version]);

  if (state.loading)
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="h-5 w-5 animate-spin text-slate-400" />
      </div>
    );
  if (state.error) return <p className="p-5 text-sm text-red-600">{state.error}</p>;

  const { node, neighbours, todo, timeline } = state.data;
  const vk = visualKind(node);
  const d = node.data || {};
  const evidence = (d.evidence || []).filter((e) => e.interaction);
  const conversations = neighbours.filter((n) => n.kind === "interaction");
  const others = neighbours.filter((n) => n.kind !== "interaction");

  return (
    <div className="flex h-full flex-col" data-testid="node-panel">
      <div className="flex items-start justify-between gap-2 border-b border-slate-200 p-4">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge color={KIND[vk].color}>
            {t(`playbook.kind.${vk}`)}
          </Badge>
          {node.scope && <Badge color="#475569">{t(`playbook.scope.${node.scope}`)}</Badge>}
          {node.mood && <Badge color={moodColor(node.mood)}>{t(`playbook.mood.${node.mood}`)}</Badge>}
          {node.kind === "lesson" && <Badge color="#0F766E">{t("playbook.panel.strength", { n: node.strength })}</Badge>}
          {d.source === "zhihu" && <Badge color="#0066FF">{t("playbook.panel.zhihu")}</Badge>}
        </div>
        <button onClick={onClose} aria-label={t("common.close")} className="text-slate-400 hover:text-slate-700">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-4 text-sm">
        <div>
          <h2 className="font-display text-lg font-semibold leading-snug text-slate-900">{node.kind === "you" ? pick(node.title, d.company_name_zh) : nodeTitle(node, t, pick, person)}</h2>
        </div>

        {todo && <RewriteAsAdvice node={node} reason={todo} onDone={onChanged} />}

        {d.rewritten_from && (
          <p className="text-xs text-slate-400" data-testid="rewritten-from">
            {t("playbook.todo.was")} “{d.rewritten_from}”
          </p>
        )}

        {node.kind === "you" && (
          <section data-testid="you-panel">
            <p className="text-slate-600">{t("playbook.you.body")}</p>
            {(d.products || []).length > 0 && (
              <>
                <h3 className="mb-1 mt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("playbook.you.products")}</h3>
                <ul className="list-disc space-y-0.5 pl-5 text-slate-700">
                  {d.products.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
              </>
            )}
          </section>
        )}

        {node.kind === "lesson" && (d.why || node.body) && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("playbook.panel.why")}</h3>
            <p className="text-slate-700">{pick(d.why || node.body, d.why_zh)}</p>
          </section>
        )}

        {node.kind === "interaction" && (
          <section className="space-y-2">
            {d.summary && <p className="text-slate-700">{pick(d.summary, d.summary_zh)}</p>}
            {d.outcome && <p className="text-slate-500">{t("playbook.panel.outcome", { outcome: pick(d.outcome, d.outcome_zh) })}</p>}
            <details>
              <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-slate-400">
                {t("playbook.panel.transcript")}
              </summary>
              <pre className="mt-2 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-sans text-xs text-slate-600">
                {node.body}
              </pre>
            </details>
          </section>
        )}

        {node.kind === "country" && d.zhida_answer && (
          <details>
            <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-slate-400">
              {t("playbook.panel.zhida", { country: pick(node.title, d.zh) })}
            </summary>
            <p className="mt-2 whitespace-pre-wrap text-xs text-slate-600">{lang === "en" && d.zhida_answer_en ? d.zhida_answer_en : d.zhida_answer}</p>
          </details>
        )}

        {(d.links || []).length > 0 && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("playbook.panel.fromZhihu")}</h3>
            <ul className="space-y-1.5">
              {d.links.map((l) => (
                <li key={l.url}>
                  <a href={l.url} target="_blank" rel="noreferrer" className="flex items-start gap-1.5 text-blue-700 hover:underline">
                    <ExternalLink className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>
                      {l.title}
                      {l.votes > 0 && <span className="ml-1 text-slate-400">👍{l.votes}</span>}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </section>
        )}

        {node.kind === "lesson" && <Timeline events={timeline} onSelect={onSelect} />}

        {conversations.length > 0 && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
              {node.kind === "lesson" ? t("playbook.panel.learnedFrom") : t("playbook.panel.conversations")}
            </h3>
            <ul className="space-y-1">
              {conversations.map((n) => {
                const ev = evidence.find((e) => e.interaction === n.id);
                return (
                  <li key={n.id}>
                    <button onClick={() => onSelect(n.id)} className="text-left text-slate-700 hover:text-slate-950 hover:underline">
                      {nodeTitle(n, t, pick, person)}
                      {ev && ev.effect !== "taught" && <span className="ml-1 text-xs text-slate-400">({t(`playbook.effect.${ev.effect}`)})</span>}
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        )}

        {others.length > 0 && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("playbook.panel.connected")}</h3>
            <ul className="space-y-1">
              {others.map((n) => (
                <li key={`${n.id}-${n.link_kind}`} className="flex items-start gap-2">
                  <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full" style={{ background: KIND[visualKind(n)]?.color }} />
                  <button onClick={() => onSelect(n.id)} className="text-left text-slate-700 hover:text-slate-950 hover:underline">
                    {nodeTitle(n, t, pick, person)}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
