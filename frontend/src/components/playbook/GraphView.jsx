import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { useT } from "../../i18n";
import { ACCENT, INK, KIND, LABEL, moodColor, MOOD_GROUP, nodeTitle, radius, visualKind } from "./theme";

const FONT = '"Geist Variable", "Geist", ui-sans-serif, system-ui, sans-serif';
const DIM = 0.15; // how far everything outside the hovered/selected neighbourhood fades
const FADE_MS = 220; // hover / select fade, time-based so it always lands on its final state
const clamp01 = (v) => Math.max(0, Math.min(1, v));
const short = (s = "") => {
  const max = /[㐀-鿿]/.test(s) ? 16 : 34;
  return s.length > max ? `${s.slice(0, max - 1).trimEnd()}…` : s;
};

// The Obsidian-style web. `highlight` is a set of node ids to pulse (new, strengthened, or used in a briefing).
export default function GraphView({ data, selectedId, highlight, onSelect }) {
  const { t, pick, country, person } = useT();
  const box = useRef(null);
  const fg = useRef(null);
  const [size, setSize] = useState({ width: 600, height: 500 });
  const [hoverId, setHoverId] = useState(null);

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

  // How connected each note is: sizes nodes and decides which labels earn a place when zoomed out.
  const degree = useMemo(() => {
    const d = new Map();
    data.links.forEach((l) => {
      d.set(l.src, (d.get(l.src) || 0) + 1);
      d.set(l.dst, (d.get(l.dst) || 0) + 1);
    });
    return d;
  }, [data.links]);
  const rOf = (n) => radius(n, degree.get(n.id) || 0);

  // The neighbourhood in focus: the hovered note wins over the selected one, like Obsidian.
  const focusId = hoverId || selectedId;
  const neighbours = useMemo(() => {
    const s = new Set();
    if (!focusId) return s;
    data.links.forEach((l) => {
      if (l.src === focusId) s.add(l.dst);
      if (l.dst === focusId) s.add(l.src);
    });
    return s;
  }, [data.links, focusId]);
  const inFocus = (id) => !focusId || id === focusId || neighbours.has(id);

  // Remember the previous neighbourhood so each node and line can fade from its old opacity to its new one.
  const trans = useRef({ id: undefined, prevId: null, prevSet: null, set: null, t0: 0, p: 1 });
  if (trans.current.id !== focusId) {
    trans.current = {
      id: focusId,
      prevId: trans.current.id ?? null,
      prevSet: trans.current.set,
      set: focusId ? new Set([focusId, ...neighbours]) : null,
      t0: performance.now(),
      p: 0,
    };
  } else if (focusId && trans.current.set?.size !== neighbours.size + 1) {
    trans.current.set = new Set([focusId, ...neighbours]); // the web changed under the same focus
  }
  const fadeTo = (prevOn, on) => {
    const from = prevOn ? 1 : DIM;
    const to = on ? 1 : DIM;
    const e = 1 - (1 - trans.current.p) ** 3; // ease-out
    return from + (to - from) * e;
  };
  const nodeAlpha = (id) => fadeTo(!trans.current.prevSet || trans.current.prevSet.has(id), inFocus(id));

  // Keep the canvas painting for a moment after the focus changes so the fade can ease in and out.
  const [fading, setFading] = useState(false);
  useEffect(() => {
    setFading(true);
    const timer = setTimeout(() => setFading(false), 600);
    return () => clearTimeout(timer);
  }, [focusId]);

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

  // Labels are collected while nodes paint and drawn last, so they sit above every dot and line.
  const labels = useRef([]);

  const labelFor = (node) => {
    if (node.kind === "you") return pick(node.title, node.data?.company_name_zh);
    if (node.kind === "country") return country(node.title);
    return short(nodeTitle(node, t, pick, person));
  };

  // How visible a node's label is at this zoom: countries and your company always; well-linked companies and contacts
  // early; the rest fade in as you zoom; the neighbourhood in focus always shows its names.
  const labelAlpha = (node, scale) => {
    if (node.id === focusId) return 1;
    // a busy hub (a country with many lessons) names only its places and people until you zoom in
    const crowded = neighbours.size > 10 && (node.kind === "lesson" || node.kind === "interaction");
    if (focusId && neighbours.has(node.id) && !crowded) return 1;
    if (node.kind === "you" || node.kind === "country") return 1;
    if (node.kind === "company" || node.kind === "contact") return (degree.get(node.id) || 0) >= 4 ? clamp01((scale - 0.6) / 0.4) : clamp01((scale - 1.2) / 0.5);
    return clamp01((scale - 2.4) / 0.6);
  };

  const draw = (node, ctx, scale) => {
    const r = rOf(node);
    const vk = visualKind(node);
    const look = KIND[vk] || KIND.company;
    // ease towards the target opacity so hovering fades the rest of the web instead of snapping
    const alpha = nodeAlpha(node.id);
    ctx.globalAlpha = alpha;

    // learning-moment glow: a soft vermilion pulse
    if (highlight?.has(node.id)) {
      const p = (Date.now() % 1600) / 1600;
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + 2 + 7 * p, 0, 2 * Math.PI);
      ctx.fillStyle = `rgba(212,64,29,${0.32 * (1 - p)})`;
      ctx.fill();
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + 1.6, 0, 2 * Math.PI);
      ctx.fillStyle = "rgba(212,64,29,0.18)";
      ctx.fill();
    }

    ctx.beginPath();
    ctx.arc(node.x, node.y, r, 0, 2 * Math.PI);
    if (look.shape === "dot") {
      ctx.fillStyle = look.color;
      ctx.fill();
    } else {
      // lessons: an ink ring; a win also carries a small centre mark
      ctx.fillStyle = "#FFFFFF";
      ctx.fill();
      ctx.lineWidth = Math.max(0.9 / scale, r * 0.26);
      ctx.strokeStyle = look.color;
      ctx.stroke();
      if (look.shape === "target") {
        ctx.beginPath();
        ctx.arc(node.x, node.y, r * 0.36, 0, 2 * Math.PI);
        ctx.fillStyle = look.color;
        ctx.fill();
      }
    }

    // mood ring: a quiet outer hairline for warm / difficult conversations and the lessons they taught
    const ring = moodColor(node.mood);
    if (ring && MOOD_GROUP[node.mood] !== "neutral" && (node.kind === "lesson" || node.kind === "interaction")) {
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + (node.kind === "lesson" ? 1.3 : 0.6), 0, 2 * Math.PI);
      ctx.lineWidth = 1 / Math.max(scale, 0.6);
      ctx.strokeStyle = ring;
      ctx.stroke();
    }

    if (node.id === selectedId) {
      ctx.globalAlpha = 1;
      ctx.lineWidth = 1.6 / scale;
      ctx.strokeStyle = ACCENT;
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + 2.4, 0, 2 * Math.PI);
      ctx.stroke();
    }

    const la = labelAlpha(node, scale) * alpha;
    if (la > 0.02) labels.current.push({ node, r, alpha: la });
    ctx.globalAlpha = 1;
  };

  const drawLabels = (ctx, scale) => {
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    const isFocus = (n) => n.id === focusId || n.id === selectedId;
    // the note in focus paints last, on top of any neighbour's label it would otherwise collide with
    labels.current.sort((a, b) => isFocus(a.node) - isFocus(b.node));
    labels.current.forEach(({ node, r, alpha }) => {
      const head = node.kind === "you" || node.kind === "country";
      const focused = isFocus(node);
      const fontSize = (head ? 12 : 11) / scale;
      ctx.font = `${head || focused ? 500 : 400} ${fontSize}px ${FONT}`;
      const text = labelFor(node);
      const y = node.y + r + 3 / scale;
      ctx.globalAlpha = alpha;
      ctx.lineJoin = "round";
      ctx.lineWidth = (focused ? 5 : 3) / scale;
      ctx.strokeStyle = focused ? "#FAFAFA" : "rgba(250,250,250,0.9)";
      ctx.strokeText(text, node.x, y);
      ctx.fillStyle = focused || node.kind === "you" ? INK : node.kind === "country" ? "#3A3D42" : LABEL;
      ctx.fillText(text, node.x, y);
    });
    ctx.globalAlpha = 1;
    labels.current = [];
  };

  const ends = (l) => [typeof l.source === "object" ? l.source.id : l.source, typeof l.target === "object" ? l.target.id : l.target];
  const touchesFocus = (l) => {
    if (!focusId) return false;
    const [s, d] = ends(l);
    return s === focusId || d === focusId;
  };
  const linkColor = (l) => {
    const [s, d] = ends(l);
    const { prevId } = trans.current;
    const a = fadeTo(!prevId || s === prevId || d === prevId, !focusId || touchesFocus(l));
    if (touchesFocus(l)) return `rgba(138,144,153,${a})`;
    const base = l.kind === "contradicts" ? [192, 80, 74] : l.kind === "sells_to" ? [226, 229, 233] : [211, 215, 220];
    return `rgba(${base.join(",")},${a})`;
  };

  return (
    <div
      ref={box}
      className="absolute inset-0 overflow-hidden bg-[#FAFAFA]"
      style={{ backgroundImage: "radial-gradient(rgba(39,41,45,0.07) 1px, transparent 1px)", backgroundSize: "22px 22px" }}
      data-testid="playbook-graph"
    >
      <style>{`[data-testid="playbook-graph"] .float-tooltip-kap{font:12px/1.4 ${FONT};color:#fff;background:${INK};border-radius:6px;padding:4px 8px;max-width:280px}`}</style>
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
          ctx.arc(n.x, n.y, rOf(n) + 2.5, 0, 2 * Math.PI);
          ctx.fill();
        }}
        onRenderFramePre={() => {
          trans.current.p = clamp01((performance.now() - trans.current.t0) / FADE_MS);
        }}
        onRenderFramePost={drawLabels}
        linkColor={linkColor}
        linkWidth={(l) => (touchesFocus(l) ? 1 : 0.6)}
        linkLineDash={(l) => (l.kind === "contradicts" ? [3, 2] : null)}
        onNodeHover={(n) => setHoverId(n ? n.id : null)}
        onNodeClick={(n) => onSelect(n.id)}
        onBackgroundClick={() => onSelect(null)}
        autoPauseRedraw={!pulsing && !fading}
        warmupTicks={80}
        cooldownTicks={120}
        onEngineStop={settle}
        backgroundColor="rgba(0,0,0,0)"
      />
    </div>
  );
}
