import { useEffect, useState } from "react";
import { AlertTriangle, Check, ChevronRight, ExternalLink, Loader2, PenLine, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { moodColor, swatchStyle, UI, visualKind, nodeTitle } from "./theme";
import "../landing/landing.css";
import { useStrings } from "../landing/shared";

// Mono header tags: "WIN · EVERYONE · STRENGTH 1"
const Tag = ({ children }) => <span className="inline-flex items-center gap-1.5 whitespace-nowrap">{children}</span>;
const Dot = () => <span className="text-[#C9CDD2]">·</span>;
const SectionLabel = ({ children, className = "" }) => <h3 className={`mb-2.5 ${UI.heading} ${className}`}>{children}</h3>;

// An Obsidian-style [[link]] row to another note in the vault.
function NoteLink({ node, title, note, onSelect }) {
  return (
    <button
      onClick={() => onSelect(node.id)}
      className="group flex w-full items-start gap-2.5 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-fill"
    >
      <span className="mt-[8px] h-2 w-2 shrink-0 rounded-full" style={swatchStyle(visualKind(node))} />
      <span className="min-w-0 flex-1 break-words text-ink">
        <span className="lp-mono text-[12px] text-[#B4B9C0]">[[</span>
        <span className="underline decoration-transparent underline-offset-4 transition-colors group-hover:decoration-ink">{title}</span>
        <span className="lp-mono text-[12px] text-[#B4B9C0]">]]</span>
      </span>
      {note && <span className="lp-mono mt-[5px] max-w-[38%] shrink-0 truncate text-right text-[10px] uppercase tracking-[0.08em] text-[rgb(140,147,156)]" title={note}>{note}</span>}
    </button>
  );
}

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
    <section className="rounded-lg border border-hairline bg-paper p-4" data-testid="todo-flag">
      <p className="flex items-start gap-2 text-[14px] text-ink">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-body" strokeWidth={1.75} />
        <span>{t("playbook.todo.flag", { reason: t(reason.startsWith("it names an email") ? "playbook.todo.email" : "playbook.todo.names", { name: reason.replace(/^it names /, "") }) })}</span>
      </p>
      {!s ? (
        <Button size="sm" variant="outline" className={`${UI.secondary} mt-3 sm:h-8 sm:text-[13px]`} disabled={!!busy} onClick={suggest} data-testid="rewrite-advice">
          {busy === "suggest" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <PenLine className="h-3.5 w-3.5" strokeWidth={1.75} />} {t("playbook.todo.rewrite")}
        </Button>
      ) : (
        <div className="mt-3 space-y-2.5" data-testid="rewrite-suggestion">
          <p className={UI.label}>{t("playbook.todo.suggestion")}</p>
          <p className="rounded-md border border-hairline bg-white p-3 text-[14px] text-ink">{lang === "zh" && s.zh ? s.zh : s.text}</p>
          <p className="text-[13px] text-[rgb(99,109,122)]">{lang === "zh" ? s.text : s.zh}</p>
          <p className="text-[13px] text-body">{s.why}</p>
          <div className="flex gap-2">
            <Button size="sm" className={`${UI.primary} sm:h-8 sm:text-[13px]`} disabled={!!busy} onClick={accept} data-testid="rewrite-accept">
              {busy === "accept" && <Loader2 className="h-3.5 w-3.5 animate-spin" />} {t("playbook.todo.accept")}
            </Button>
            <Button size="sm" variant="ghost" className="h-8 rounded-lg text-[13px] text-body hover:bg-fill hover:text-ink" disabled={!!busy} onClick={() => setS(null)}>
              {t("common.cancel")}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

// A lesson's story: taught by -> confirmed by -> used in (applied, with the agent's line), oldest first.
// A plain list; the "applied ✓" chip is the one vermilion mark: the moment the lesson paid off.
function Timeline({ events, onSelect }) {
  const { t, pick, fmt } = useT();
  if (!events?.length) return null;
  const where = (e) => e.company || e.contact || "";
  const label = (e) => {
    if (e.type === "taught" && e.source === "zhihu") return t("playbook.tl.zhihu");
    if (e.type === "used") return t(e.kind === "email" ? "playbook.tl.usedEmail" : "playbook.tl.usedCall", { who: where(e) });
    const how = e.channel === "rehearsal" || e.channel === "browser" ? t("playbook.tl.practiceCall") : e.channel === "email" ? t("playbook.tl.email") : t("playbook.tl.call");
    return t(`playbook.tl.${e.type}`, { how, who: where(e) });
  };
  return (
    <section data-testid="lesson-timeline">
      <SectionLabel>{t("playbook.tl.title")}</SectionLabel>
      <ol className="space-y-5">
        {events.map((e, i) => (
          <li key={i} data-testid={`tl-${e.type}`}>
            <p className="lp-mono text-[11px] uppercase tracking-[0.06em] text-[rgb(140,147,156)]">{fmt.dayTime(e.at)}</p>
            <p className="mt-0.5 text-[14px] font-medium leading-snug text-ink">
              {e.interaction_id && e.type !== "used" ? (
                <button onClick={() => onSelect(e.interaction_id)} className="text-left underline decoration-hairline underline-offset-4 hover:decoration-ink">
                  {label(e)}
                </button>
              ) : (
                label(e)
              )}
              {e.type === "used" && e.applied === true && e.kind === "call" && (
                <span className="ml-2 inline-flex translate-y-[-1px] items-center gap-1 rounded-md bg-seal-soft px-1.5 py-px align-middle text-[11px] font-medium text-seal-deep">
                  <Check className="h-3 w-3" strokeWidth={2} />
                  {t("playbook.tl.applied")}
                </span>
              )}
              {e.type === "used" && e.applied === false && (
                <span className="ml-2 inline-flex translate-y-[-1px] items-center rounded-md bg-fill px-1.5 py-px align-middle text-[11px] font-normal text-body">{t("playbook.tl.notApplied")}</span>
              )}
            </p>
            {e.type === "used" && e.applied && (e.quote_en || e.quote) ? (
              <p className="mt-1.5 text-[13px] leading-relaxed text-body">“{pick(e.quote_en, e.quote_zh) || e.quote}”</p>
            ) : e.type === "taught" && e.source === "zhihu" ? (
              e.links?.[0] && (
                <a href={e.links[0].url} target="_blank" rel="noreferrer" className="mt-1 block text-[13px] text-ink underline decoration-hairline underline-offset-4 hover:decoration-ink">
                  {e.links[0].title}
                </a>
              )
            ) : (
              e.quote && e.type !== "used" && <p className="mt-1 text-[13px] leading-relaxed text-body">{pick(e.quote, e.quote_zh)}</p>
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
  // effects saved by practice calls have no i18n key yet; never show a raw key
  const fx = useStrings({
    en: { "practice agrees": "practice agrees", "practice disagrees": "practice disagrees" },
    zh: { "practice agrees": "演练印证", "practice disagrees": "演练相左" },
  });
  const effectLabel = (e) => {
    const key = `playbook.effect.${e}`;
    const s = t(key);
    return s && s !== key ? s : fx[e] || String(e).replace(/_/g, " ");
  };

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
        <Loader2 className="h-5 w-5 animate-spin text-body" strokeWidth={1.75} />
      </div>
    );
  if (state.error)
    return (
      <div className="flex items-start justify-between gap-3 p-6">
        <p className="text-[14px] text-red-600">{state.error}</p>
        <button onClick={onClose} aria-label={t("common.close")} className="rounded-md p-1 text-[rgb(160,166,174)] hover:bg-fill hover:text-ink">
          <X className="h-4 w-4" strokeWidth={1.75} />
        </button>
      </div>
    );

  const { node, neighbours, todo, timeline } = state.data;
  const vk = visualKind(node);
  const d = node.data || {};
  const evidence = (d.evidence || []).filter((e) => e.interaction);
  const conversations = neighbours.filter((n) => n.kind === "interaction");
  const others = neighbours.filter((n) => n.kind !== "interaction");

  return (
    <div className="flex h-full flex-col" data-testid="node-panel">
      <div className="flex items-center justify-between gap-3 border-b border-hairline px-6 py-3.5">
        <div className={`flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 ${UI.tag}`}>
          <Tag>
            <span className="h-2 w-2 rounded-full" style={swatchStyle(vk)} />
            <span className="text-ink">{t(`playbook.kind.${vk}`)}</span>
          </Tag>
          {node.scope && (
            <>
              <Dot />
              <Tag>{t(`playbook.scope.${node.scope}`)}</Tag>
            </>
          )}
          {node.kind === "lesson" && (
            <>
              <Dot />
              <Tag>{t("playbook.panel.strength", { n: node.strength })}</Tag>
            </>
          )}
          {node.mood && (
            <>
              <Dot />
              <Tag>
                <span className="h-2 w-2 rounded-full border-[1.5px] bg-white" style={{ borderColor: moodColor(node.mood) }} />
                {t(`playbook.mood.${node.mood}`)}
              </Tag>
            </>
          )}
          {d.source === "zhihu" && (
            <>
              <Dot />
              <Tag>{t("playbook.panel.zhihu")}</Tag>
            </>
          )}
        </div>
        <button onClick={onClose} aria-label={t("common.close")} className="shrink-0 rounded-md p-1 text-[rgb(160,166,174)] transition-colors hover:bg-fill hover:text-ink">
          <X className="h-4 w-4" strokeWidth={1.75} />
        </button>
      </div>

      <div className="flex-1 space-y-7 overflow-y-auto px-6 pb-10 pt-6 text-[14px] leading-relaxed text-body">
        <h2 className="break-words text-[24px] font-medium leading-[1.2] tracking-[-0.02em] text-ink">
          {node.kind === "you" ? pick(node.title, d.company_name_zh) : nodeTitle(node, t, pick, person)}
        </h2>

        {todo && <RewriteAsAdvice node={node} reason={todo} onDone={onChanged} />}

        {d.rewritten_from && (
          <p className="-mt-4 text-[13px] text-[rgb(99,109,122)]" data-testid="rewritten-from">
            {t("playbook.todo.was")} “{d.rewritten_from}”
          </p>
        )}

        {node.kind === "you" && (
          <section data-testid="you-panel">
            <p>{t("playbook.you.body")}</p>
            {(d.products || []).length > 0 && (
              <>
                <SectionLabel className="mt-5">{t("playbook.you.products")}</SectionLabel>
                <ul className="space-y-1">
                  {d.products.map((p) => (
                    <li key={p} className="text-ink">
                      {p}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>
        )}

        {node.kind === "lesson" && (d.why || node.body) && (
          <section>
            <SectionLabel>{t("playbook.panel.why")}</SectionLabel>
            <p className="text-[15px] text-ink">{pick(d.why || node.body, d.why_zh)}</p>
          </section>
        )}

        {node.kind === "interaction" && (
          <section className="space-y-3">
            {d.summary && <p className="text-[15px] text-ink">{pick(d.summary, d.summary_zh)}</p>}
            {d.outcome && <p>{t("playbook.panel.outcome", { outcome: pick(d.outcome, d.outcome_zh) })}</p>}
            <details className="group">
              <summary className={`flex cursor-pointer list-none items-center gap-1.5 ${UI.label} hover:text-body [&::-webkit-details-marker]:hidden`}>
                <ChevronRight className="h-3.5 w-3.5 transition-transform group-open:rotate-90" strokeWidth={1.75} />
                {t("playbook.panel.transcript")}
              </summary>
              <pre className="mt-3 whitespace-pre-wrap rounded-lg border border-hairline bg-paper p-4 font-sans text-[13px] leading-relaxed text-body">{node.body}</pre>
            </details>
          </section>
        )}

        {node.kind === "country" && d.zhida_answer && (
          <details className="group">
            <summary className={`flex cursor-pointer list-none items-center gap-1.5 ${UI.label} hover:text-body [&::-webkit-details-marker]:hidden`}>
              <ChevronRight className="h-3.5 w-3.5 transition-transform group-open:rotate-90" strokeWidth={1.75} />
              {t("playbook.panel.zhida", { country: pick(node.title, d.zh) })}
            </summary>
            <p className="mt-3 whitespace-pre-wrap text-[13px] leading-relaxed text-body">{lang === "en" && d.zhida_answer_en ? d.zhida_answer_en : d.zhida_answer}</p>
          </details>
        )}

        {(d.links || []).length > 0 && (
          <section>
            <SectionLabel>{t("playbook.panel.fromZhihu")}</SectionLabel>
            <ul className="space-y-2">
              {d.links.map((l) => (
                <li key={l.url}>
                  <a href={l.url} target="_blank" rel="noreferrer" className="group flex items-start gap-2 text-ink">
                    <ExternalLink className="mt-1 h-3.5 w-3.5 shrink-0 text-body" strokeWidth={1.75} />
                    <span>
                      <span className="underline decoration-hairline underline-offset-4 group-hover:decoration-ink">{l.title}</span>
                      {l.votes > 0 && <span className="lp-mono ml-1.5 text-[11px] text-[rgb(99,109,122)]">▲ {l.votes}</span>}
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
            <SectionLabel>{node.kind === "lesson" ? t("playbook.panel.learnedFrom") : t("playbook.panel.conversations")}</SectionLabel>
            <ul className="-mx-2">
              {conversations.map((n) => {
                const ev = evidence.find((e) => e.interaction === n.id);
                return (
                  <li key={n.id}>
                    <NoteLink node={n} onSelect={onSelect} title={nodeTitle(n, t, pick, person)} note={ev && ev.effect !== "taught" ? effectLabel(ev.effect) : null} />
                  </li>
                );
              })}
            </ul>
          </section>
        )}

        {others.length > 0 && (
          <section>
            <SectionLabel>{t("playbook.panel.connected")}</SectionLabel>
            <ul className="-mx-2">
              {others.map((n) => (
                <li key={`${n.id}-${n.link_kind}`}>
                  <NoteLink node={n} onSelect={onSelect} title={nodeTitle(n, t, pick, person)} note={t(`playbook.kind.${visualKind(n)}`)} />
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
