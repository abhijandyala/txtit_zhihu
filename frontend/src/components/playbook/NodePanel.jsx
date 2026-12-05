import { useEffect, useState } from "react";
import { ExternalLink, Loader2, X } from "lucide-react";
import { api, errMsg } from "../../lib/api";
import { KIND, SCOPE_LABEL, moodColor, visualKind } from "./theme";

const Badge = ({ color, children }) => (
  <span className="rounded-md px-2 py-0.5 text-xs font-medium" style={{ background: `${color}22`, color }}>
    {children}
  </span>
);

// The note for one dot: what it is, why we know it, and what it connects to.
export default function NodePanel({ nodeId, version, onSelect, onClose }) {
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

  const { node, neighbours } = state.data;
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
            {KIND[vk].label} · {KIND[vk].zh}
          </Badge>
          {node.scope && <Badge color="#475569">{SCOPE_LABEL[node.scope]}</Badge>}
          {node.mood && <Badge color={moodColor(node.mood)}>{node.mood}</Badge>}
          {node.kind === "lesson" && <Badge color="#0F766E">strength {node.strength}</Badge>}
          {d.source === "zhihu" && <Badge color="#0066FF">知乎 Zhihu</Badge>}
        </div>
        <button onClick={onClose} aria-label="Close" className="text-slate-400 hover:text-slate-700">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-4 text-sm">
        <div>
          <h2 className="font-display text-lg font-semibold leading-snug text-slate-900">{node.title}</h2>
          {d.zh && <p className="mt-1 text-slate-500">{d.zh}</p>}
        </div>

        {node.kind === "lesson" && (d.why || node.body) && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Why</h3>
            <p className="text-slate-700">{d.why || node.body}</p>
          </section>
        )}

        {node.kind === "interaction" && (
          <section className="space-y-2">
            {d.summary && <p className="text-slate-700">{d.summary}</p>}
            {d.outcome && <p className="text-slate-500">Outcome: {d.outcome}</p>}
            <details>
              <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-slate-400">
                Transcript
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
              Zhihu Zhida (知乎直答) on selling to {node.title}
            </summary>
            <p className="mt-2 whitespace-pre-wrap text-xs text-slate-600">{d.zhida_answer}</p>
          </details>
        )}

        {(d.links || []).length > 0 && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">From Zhihu</h3>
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

        {conversations.length > 0 && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
              {node.kind === "lesson" ? "Learned from" : "Conversations"}
            </h3>
            <ul className="space-y-1">
              {conversations.map((n) => {
                const ev = evidence.find((e) => e.interaction === n.id);
                return (
                  <li key={n.id}>
                    <button onClick={() => onSelect(n.id)} className="text-left text-slate-700 hover:text-slate-950 hover:underline">
                      {n.title}
                      {ev && ev.effect !== "taught" && <span className="ml-1 text-xs text-slate-400">({ev.effect})</span>}
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        )}

        {others.length > 0 && (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Connected</h3>
            <ul className="space-y-1">
              {others.map((n) => (
                <li key={`${n.id}-${n.link_kind}`} className="flex items-start gap-2">
                  <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full" style={{ background: KIND[visualKind(n)]?.color }} />
                  <button onClick={() => onSelect(n.id)} className="text-left text-slate-700 hover:text-slate-950 hover:underline">
                    {n.title}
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
