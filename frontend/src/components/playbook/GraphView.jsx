import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { useT } from "../../i18n";
import { KIND, moodColor, nodeTitle, radius, showsLabel, visualKind } from "./theme";

// The Obsidian-style web. `highlight` is a set of node ids to pulse (new, strengthened, or used in a briefing).
export default function GraphView({ data, selectedId, highlight, onSelect }) {
  const { t, pick, country, person } = useT();
  const box = useRef(null);
  const fg = useRef(null);
  const [size, setSize] = useState({ width: 600, height: 500 });

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setSize({ width: e.contentRect.width, height: e.contentRect.height }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // react-force-graph mutates link objects, so give it fresh copies; keep node positions between updates.
  const prev = useRef(new Map());
  const graphData = useMemo(() => {
    const nodes = data.nodes.map((n) => {
      const old = prev.current.get(n.id);
      // "Your company" sits fixed in the middle; everything else arranges around it
      if (n.kind === "you") return { ...n, fx: 0, fy: 0 };
      return old ? { ...n, x: old.x, y: old.y, vx: old.vx, vy: old.vy } : { ...n };
    });
    prev.current = new Map(nodes.map((n) => [n.id, n]));
    return { nodes, links: data.links.map((l) => ({ ...l })) };
  }, [data]);

  // Development only: lets the QA browser test read positions and zoom (stripped from production builds).
  useEffect(() => {
    if (process.env.NODE_ENV !== "production") window.__playbookGraph = { fg: fg.current, data: graphData, highlight: [...(highlight || [])] };
  }, [graphData, highlight]);

  useEffect(() => {
    const g = fg.current;
    if (!g) return;
    g.d3Force("charge")?.strength(-220);
    g.d3Force("link")?.distance((l) => (l.kind === "sells_to" ? 150 : l.kind === "applies_to" ? 55 : l.kind === "taught" ? 45 : 80));
  }, [graphData]);

  const neighbours = useMemo(() => {
    const s = new Set();
    if (!selectedId) return s;
    data.links.forEach((l) => {
      if (l.src === selectedId) s.add(l.dst);
      if (l.dst === selectedId) s.add(l.src);
    });
    return s;
  }, [data.links, selectedId]);

  const pulsing = highlight && highlight.size > 0;

  // Frame the whole web when the layout settles and when the box changes size.
  const MAX_ZOOM = 2; // a small web shouldn't blow up to fill the screen
  const PAD = 80;
  const fit = () => {
    const g = fg.current;
    const bb = g?.getGraphBbox();
    if (!bb) return;
    const w = Math.max(bb.x[1] - bb.x[0], 1);
    const h = Math.max(bb.y[1] - bb.y[0], 1);
    const z = Math.min(MAX_ZOOM, (size.width - 2 * PAD) / w, (size.height - 2 * PAD) / h);
    g.centerAt((bb.x[0] + bb.x[1]) / 2, (bb.y[0] + bb.y[1]) / 2, 300);
    g.zoom(Math.max(z, 0.2), 300);
  };
  // Frame the whole web on the first layout and when nodes are added; after that the user's zoom is theirs: a side
  // panel opening (the box resizes) keeps the zoom and centres the selected node instead of jumping back out.
  const fitted = useRef(false);
  const nodeCount = data.nodes.length;
  useEffect(() => {
    fitted.current = false;
  }, [nodeCount]);
  const selRef = useRef(selectedId);
  selRef.current = selectedId;
  const settle = () => {
    if (fitted.current) return;
    fit();
    fitted.current = true;
  };
  useEffect(() => {
    const t = setTimeout(() => {
      const g = fg.current;
      const n = selRef.current && graphData.nodes.find((x) => x.id === selRef.current);
      if (!fitted.current || !g) fit();
      else if (n) g.centerAt(n.x, n.y, 300);
    }, 250);
    return () => clearTimeout(t);
    // Only when the box changes size; the helpers read the latest values themselves.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [size.width, size.height]);

  const draw = (node, ctx, scale) => {
    const r = radius(node);
    const vk = visualKind(node);
    const dim = selectedId && node.id !== selectedId && !neighbours.has(node.id);
    ctx.globalAlpha = dim ? 0.25 : 1;

    if (highlight?.has(node.id)) {
      const t = (Date.now() % 1400) / 1400;
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + 3 + 6 * t, 0, 2 * Math.PI);
      ctx.fillStyle = `rgba(239,159,39,${0.45 * (1 - t)})`;
      ctx.fill();
    }

    ctx.beginPath();
    ctx.arc(node.x, node.y, r, 0, 2 * Math.PI);
    ctx.fillStyle = KIND[vk]?.color || "#999";
    ctx.fill();

    const ring = moodColor(node.mood);
    if (ring && (node.kind === "lesson" || node.kind === "interaction")) {
      ctx.lineWidth = 1.6 / Math.max(scale, 0.6);
      ctx.strokeStyle = ring;
      ctx.stroke();
    }
    if (node.id === selectedId) {
      ctx.lineWidth = 2 / scale;
      ctx.strokeStyle = "#0F172A";
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + 2.5, 0, 2 * Math.PI);
      ctx.stroke();
    }

    if (showsLabel(node) && (scale > 0.9 || node.kind === "country" || node.kind === "you")) {
      const big = node.kind === "you" ? 15 : node.kind === "country" ? 13 : 11;
      const fontSize = big / scale;
      ctx.font = `${node.kind === "you" ? 700 : node.kind === "country" ? 600 : 400} ${fontSize}px "Inter Variable", sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillStyle = "#334155";
      const label = node.kind === "you" ? pick(node.title, node.data?.company_name_zh) : node.kind === "country" ? country(node.title) : node.title;
      ctx.fillText(label, node.x, node.y + r + 2 / scale);
    }
    ctx.globalAlpha = 1;
  };

  return (
    <div ref={box} className="absolute inset-0 overflow-hidden" data-testid="playbook-graph">
      <ForceGraph2D
        ref={fg}
        width={size.width}
        height={size.height}
        graphData={graphData}
        nodeId="id"
        linkSource="src"
        linkTarget="dst"
        nodeLabel={(n) => `${t(`playbook.kind.${visualKind(n)}`)}: ${nodeTitle(n, t, pick, person)}`}
        nodeCanvasObject={draw}
        nodePointerAreaPaint={(n, color, ctx) => {
          ctx.fillStyle = color;
          ctx.beginPath();
          ctx.arc(n.x, n.y, radius(n) + 2, 0, 2 * Math.PI);
          ctx.fill();
        }}
        linkColor={(l) => {
          if (l.kind === "sells_to") return "rgba(15,23,42,0.18)";
          const s = typeof l.source === "object" ? l.source.id : l.source;
          const t = typeof l.target === "object" ? l.target.id : l.target;
          if (selectedId && (s === selectedId || t === selectedId)) return "rgba(15,23,42,0.55)";
          if (l.kind === "confirms") return "rgba(99,153,34,0.5)";
          if (l.kind === "contradicts") return "rgba(220,38,38,0.5)";
          return "rgba(148,163,184,0.35)";
        }}
        linkWidth={(l) => (l.kind === "confirms" || l.kind === "contradicts" ? 1.4 : 0.8)}
        linkLineDash={(l) => (l.kind === "contradicts" ? [3, 2] : null)}
        onNodeClick={(n) => onSelect(n.id)}
        onBackgroundClick={() => onSelect(null)}
        autoPauseRedraw={!pulsing}
        warmupTicks={80}
        cooldownTicks={120}
        onEngineStop={settle}
        backgroundColor="rgba(0,0,0,0)"
      />
    </div>
  );
}
