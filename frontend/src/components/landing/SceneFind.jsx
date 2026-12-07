// Scene: "Find buyers". A search line writes itself, a lens on East Asia wakes up around Japan, three ranked buyers
// rise in with their fit scores counting up, a note from exporters on Zhihu slides in, and the top match takes the accent.
// Beats (ms): bar 400 · type 1800 · map 1400 · results 1500 · note 1200 · accent 1200 · hold 2200 (≈ 9.7 s loop).
import { useEffect, useId, useState } from "react";
import { AnimatePresence, animate, motion, useMotionValue, useTransform } from "motion/react";
import { Quote, Search } from "lucide-react";
import { C, CARD, EASE, Stage, T, useTimeline } from "./scene";
import { useStrings } from "./shared";

const STEPS = [400, 1800, 1400, 1500, 1200, 1200];
const B = { bar: 0, type: 1, map: 2, results: 3, note: 4, accent: 5 };
const FILL = { position: "absolute", left: 0, top: 0, width: "100%", height: "100%" };

// ---- the lens: an orthographic globe (radius R) seen through a round window centred on East Asia ----
const LAT0 = 31;
const LON0 = 129;
const R = 380;
const LX = 230;
const LY = 334;
const LR = 156;
const rad = (d) => (d * Math.PI) / 180;
const proj = (lat, lon) => {
  const p = rad(lat);
  const l = rad(lon - LON0);
  const p0 = rad(LAT0);
  return [LX + R * Math.cos(p) * Math.sin(l), LY - R * (Math.cos(p0) * Math.sin(p) - Math.sin(p0) * Math.cos(p) * Math.cos(l))];
};
const line = (pts) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
const range = (a, b, s) => Array.from({ length: Math.floor((b - a) / s) + 1 }, (_, i) => a + i * s);

const GRATICULE = [
  ...range(0, 60, 10).map((lat) => line(range(80, 180, 2).map((lon) => proj(lat, lon)))),
  ...range(90, 170, 10).map((lon) => line(range(-20, 80, 2).map((lat) => proj(lat, lon)))),
];

// Japan, as a chain of dots from Hokkaido down to the Ryukyu islands
const JAPAN = [
  [44.2, 142.6], [43.1, 141.3], [42.7, 143.6], [41.1, 140.9], [39.7, 140.2], [38.3, 140.9], [37.2, 140.2],
  [36.4, 139.6], [35.6, 139.7], [35.1, 137.0], [34.7, 135.5], [34.4, 133.0], [33.7, 133.6], [34.1, 131.4],
  [33.5, 130.4], [32.7, 130.7], [31.6, 130.6], [28.3, 129.5], [26.3, 127.8], [24.4, 124.2],
].map(([a, o]) => proj(a, o));
const JP_C = proj(36.2, 138.4);
const TOKYO = proj(35.6, 139.7);
const SZ = proj(22.5, 114.1); // Shenzhen: where the seller is

const DOTS = [];
range(-5, 65, 5).forEach((lat) => range(95, 165, 5).forEach((lon) => {
  const [x, y] = proj(lat, lon);
  const d = Math.hypot(x - LX, y - LY);
  if (d > LR - 8) return;
  DOTS.push({ x, y, o: 0.55 * (1 - (d / LR) ** 3) + 0.12, w: Math.hypot(x - JP_C[0], y - JP_C[1]) });
}));

const ARC = (() => {
  const [sx, sy] = SZ;
  const [tx, ty] = TOKYO;
  const mx = (sx + tx) / 2;
  const my = (sy + ty) / 2;
  return `M${sx.toFixed(1)} ${sy.toFixed(1)} Q${(mx - 26).toFixed(1)} ${(my - 52).toFixed(1)} ${tx.toFixed(1)} ${ty.toFixed(1)}`;
})();

// ---- the ranked buyers (names are content; reasons are labels) ----
const CARD_X = 452;
const CARD_W = 390;
const CARD_H = 76;
const CARD_Y = [136, 224, 312];
const NOTE_Y = 408;

// Letters typing themselves (one timer per character; parent decides when it starts)
function useTyped(len, on, ms, paused) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!on || paused || n >= len) return undefined;
    const id = setTimeout(() => setN((k) => Math.min(len, k + 1)), ms);
    return () => clearTimeout(id);
  }, [on, paused, n, len, ms]);
  return n;
}

// A number counting up once it is switched on
function Count({ to, on, still, duration = 1.1 }) {
  const mv = useMotionValue(still ? to : 0);
  const text = useTransform(mv, (v) => String(Math.round(v)));
  useEffect(() => {
    if (!on || still) return undefined;
    const c = animate(mv, to, { duration, ease: EASE });
    return () => c.stop();
  }, [on, still, to, duration, mv]);
  return <motion.span>{text}</motion.span>;
}

const Caret = () => (
  <motion.span style={{ display: "inline-block", width: 1.5, height: 22, background: C.ink, marginLeft: 2, verticalAlign: "-4px" }}
    animate={{ opacity: [1, 1, 0, 0] }} transition={{ duration: 1, repeat: Infinity, times: [0, 0.5, 0.55, 1], ease: "linear" }} />
);

function Frame({ s, step, still, paused }) {
  const at = (k) => still || step >= k;
  const from = (v) => (still ? false : v);
  const q = s.query;
  const typed = useTyped(q.length, at(B.type), Math.max(16, 1350 / q.length), paused);
  const shown = still || step >= B.map ? q.length : typed;
  const typing = !still && shown < q.length;
  const lens = at(B.map);
  const top = at(B.accent);
  const clip = `sf-lens-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;

  return (
    <>
      {/* 1. The search line */}
      <motion.div initial={from({ opacity: 0, y: 10 })} animate={{ opacity: 1, y: 0 }} transition={T(0.6)}
        style={{ ...CARD, boxSizing: "border-box", position: "absolute", left: 60, top: 40, width: 782, height: 64, borderRadius: 16,
          display: "flex", alignItems: "center", gap: 14, padding: "0 22px" }}>
        <Search size={20} strokeWidth={1.5} color={C.mute} style={{ flexShrink: 0 }} />
        <div style={{ fontSize: 19, letterSpacing: "-0.01em", whiteSpace: "nowrap", color: C.ink, minWidth: 0 }}>
          {shown === 0 ? <span style={{ color: C.faint }}>{s.placeholder}</span> : q.slice(0, shown)}
          {typing && <Caret />}
        </div>
        <motion.div initial={from({ opacity: 0, x: 8 })} animate={at(B.results) ? { opacity: 1, x: 0 } : { opacity: 0, x: 8 }}
          transition={T(0.5)} style={{ marginLeft: "auto", fontSize: 14, color: C.mute, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }}>
          <Count to={12} on={at(B.results)} still={still} duration={0.8} /> {s.matches}
        </motion.div>
      </motion.div>

      {/* 2. The lens: graticule draws, dots wake in a ripple out from Japan, one pulse, a line from Shenzhen */}
      <svg width={900} height={560} style={{ position: "absolute", left: 0, top: 0, overflow: "visible" }}>
        <defs><clipPath id={clip}><circle cx={LX} cy={LY} r={LR} /></clipPath></defs>
        <motion.circle cx={LX} cy={LY} r={LR} fill={C.white} stroke={C.line} strokeWidth={1}
          initial={from({ opacity: 0 })} animate={{ opacity: lens ? 1 : 0 }} transition={T(0.6)} />
        <g clipPath={`url(#${clip})`}>
          {GRATICULE.map((d, i) => (
            <motion.path key={d} d={d} fill="none" stroke={C.line} strokeWidth={1}
              initial={from({ pathLength: 0, opacity: 0 })} animate={lens ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0 }}
              transition={T(1.3, 0.1 + i * 0.03)} />
          ))}
          {DOTS.map((d) => (
            <motion.circle key={`${d.x}-${d.y}`} cx={d.x} cy={d.y} r={1.4} fill={C.faint}
              initial={from({ opacity: 0 })} animate={{ opacity: lens ? [0, Math.min(1, d.o * 2), d.o] : 0 }}
              transition={{ duration: 0.9, delay: 0.5 + d.w * 0.0045, ease: EASE, times: [0, 0.35, 1] }} />
          ))}
        </g>
        <motion.circle cx={JP_C[0]} cy={JP_C[1]} fill="none" stroke={C.ink} strokeWidth={1}
          initial={from({ r: 6, opacity: 0 })} animate={lens ? { r: [6, 74], opacity: [0.45, 0] } : { r: 6, opacity: 0 }}
          transition={{ duration: 1.3, delay: 0.45, ease: EASE }} />
        <motion.path d={ARC} fill="none" stroke={C.mute} strokeWidth={1.25} strokeLinecap="round"
          initial={from({ pathLength: 0, opacity: 0 })} animate={lens ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0 }}
          transition={T(1.1, 0.7)} />
        {JAPAN.map(([x, y], i) => (
          <motion.circle key={i} cx={x} cy={y} r={i > 16 ? 2.2 : 2.8} fill={C.ink}
            initial={from({ opacity: 0 })} animate={{ opacity: lens ? 1 : 0 }} transition={T(0.4, 0.25 + i * 0.03)} />
        ))}
        <motion.circle cx={SZ[0]} cy={SZ[1]} r={4} fill={C.white} stroke={C.ink} strokeWidth={1.5}
          initial={from({ opacity: 0 })} animate={{ opacity: lens ? 1 : 0 }} transition={T(0.4, 0.6)} />
      </svg>
      <motion.div initial={from({ opacity: 0 })} animate={{ opacity: lens ? 1 : 0 }} transition={T(0.5, 0.9)}
        style={{ position: "absolute", left: SZ[0] - 60, top: SZ[1] + 10, width: 120, textAlign: "center", fontSize: 13, color: C.mute }}>
        {s.shenzhen}
      </motion.div>
      <motion.div initial={from({ opacity: 0 })} animate={{ opacity: lens ? 1 : 0 }} transition={T(0.5, 1)}
        style={{ position: "absolute", left: TOKYO[0] + 14, top: TOKYO[1] + 2, fontSize: 13, fontWeight: 550, color: C.ink }}>
        {s.japan}
      </motion.div>

      {/* 3. Ranked buyers rise in; scores count up */}
      {s.buyers.map((b, i) => {
        const isTop = i === 0;
        return (
          <motion.div key={b.name} initial={from({ opacity: 0, y: 16 })}
            animate={at(B.results) ? { opacity: 1, y: 0 } : { opacity: 0, y: 16 }} transition={T(0.7, i * 0.14)}
            style={{ ...CARD, boxSizing: "border-box", position: "absolute", left: CARD_X, top: CARD_Y[i], width: CARD_W, height: CARD_H,
              display: "flex", alignItems: "center", gap: 16, padding: "0 20px" }}>
            <span className="lp-mono" style={{ fontSize: 12, color: C.faint, width: 18 }}>{`0${i + 1}`}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 16, fontWeight: 600, color: C.ink, letterSpacing: "-0.01em", whiteSpace: "nowrap" }}>
                {b.name}{b.jp && <span style={{ fontSize: 13, fontWeight: 400, color: C.faint, marginLeft: 8 }}>{b.jp}</span>}
              </div>
              <div style={{ fontSize: 13.5, color: C.body, marginTop: 5, whiteSpace: "nowrap" }}>{b.why}</div>
            </div>
            <div style={{ width: 64, textAlign: "right" }}>
              <motion.div animate={{ color: isTop && top ? C.seal : C.ink }} transition={T(0.5)}
                style={{ fontSize: 26, fontWeight: 600, lineHeight: 1, letterSpacing: "-0.02em", fontVariantNumeric: "tabular-nums" }}>
                <Count to={b.fit} on={at(B.results)} still={still} duration={1.2 + i * 0.1} />
                <span style={{ fontSize: 11, fontWeight: 400, color: C.mute, marginLeft: 3, letterSpacing: 0 }}>{s.fit}</span>
              </motion.div>
              <div style={{ height: 3, borderRadius: 2, background: C.fog, marginTop: 9, overflow: "hidden" }}>
                <motion.div initial={from({ scaleX: 0 })}
                  animate={{ scaleX: at(B.results) ? b.fit / 100 : 0, backgroundColor: isTop && top ? C.seal : C.ink }}
                  transition={{ scaleX: T(1.2 + i * 0.1, i * 0.14), backgroundColor: T(0.5) }}
                  style={{ height: "100%", transformOrigin: "0 50%", background: C.ink }} />
              </div>
            </div>
            {isTop && (
              <>
                <motion.div initial={from({ opacity: 0 })} animate={{ opacity: top ? 1 : 0 }} transition={T(0.6)}
                  style={{ position: "absolute", inset: -1, borderRadius: 14, border: `1.5px solid ${C.seal}`, pointerEvents: "none" }} />
                <motion.div initial={from({ opacity: 0, y: 4 })} animate={top ? { opacity: 1, y: 0 } : { opacity: 0, y: 4 }} transition={T(0.5, 0.1)}
                  style={{ position: "absolute", top: -11, right: 18, fontSize: 11.5, fontWeight: 550, color: C.seal, background: C.sealSoft,
                    padding: "3px 9px", borderRadius: 999, whiteSpace: "nowrap" }}>
                  {s.best}
                </motion.div>
              </>
            )}
          </motion.div>
        );
      })}

      {/* 4. What exporters on Zhihu say */}
      <motion.div initial={from({ opacity: 0, x: 24 })} animate={at(B.note) ? { opacity: 1, x: 0 } : { opacity: 0, x: 24 }}
        transition={T(0.8)}
        style={{ ...CARD, boxSizing: "border-box", position: "absolute", left: CARD_X, top: NOTE_Y, width: CARD_W, height: 72, background: C.white,
          display: "flex", alignItems: "center", gap: 14, padding: "0 20px" }}>
        <span style={{ width: 34, height: 34, borderRadius: 999, background: C.fog, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
          <Quote size={15} strokeWidth={1.5} color={C.body} />
        </span>
        <div style={{ minWidth: 0 }}>
          <div style={{ fontSize: 12.5, color: C.mute }}>{s.noteFrom}</div>
          <div style={{ fontSize: 14.5, color: C.ink, marginTop: 3, whiteSpace: "nowrap" }}>{s.note}</div>
        </div>
      </motion.div>
    </>
  );
}

export default function SceneFind({ active = true }) {
  const s = useStrings({
    en: {
      label: "Txtit searches for LED lighting wholesalers in Japan that supply business hotels, finds 12 matches and ranks the top three by fit: Ishigaki Denzai 91, Hokkaido Sasaki Shokai 85, Nakamura Corporation 84.",
      placeholder: "Describe the buyers you want",
      query: "LED lighting wholesalers in Japan that supply business hotels",
      matches: "matches",
      shenzhen: "Shenzhen",
      japan: "Japan",
      fit: "fit",
      best: "Best match",
      noteFrom: "From exporters on Zhihu",
      note: "Lead with PSE status and test reports",
      buyers: [
        { name: "Ishigaki Denzai", jp: "石垣電材", fit: 91, why: "Supplies business hotels" },
        { name: "Hokkaido Sasaki Shokai", fit: 85, why: "Lighting wholesaler, Hokkaido" },
        { name: "Nakamura Corporation", fit: 84, why: "Commercial lighting distributor" },
      ],
    },
    zh: {
      label: "Txtit 搜索为日本商务酒店供货的 LED 照明批发商，找到 12 个匹配，并按匹配度排出前三：Ishigaki Denzai（石垣電材）91 分、Hokkaido Sasaki Shokai 85 分、Nakamura Corporation 84 分。",
      placeholder: "描述你想找的买家",
      query: "日本为商务酒店供货的 LED 照明批发商",
      matches: "个匹配",
      shenzhen: "深圳",
      japan: "日本",
      fit: "分",
      best: "最佳匹配",
      noteFrom: "来自知乎上的出口商",
      note: "先说明 PSE 认证情况和检测报告",
      buyers: [
        { name: "Ishigaki Denzai", jp: "石垣電材", fit: 91, why: "为商务酒店供货" },
        { name: "Hokkaido Sasaki Shokai", fit: 85, why: "北海道照明批发商" },
        { name: "Nakamura Corporation", fit: 84, why: "商业照明分销商" },
      ],
    },
  });
  const { ref, step, run, reduce } = useTimeline(STEPS, { active });
  return (
    <Stage label={s.label}>
      <div ref={ref} style={FILL}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={run} style={FILL} exit={{ opacity: 0, transition: T(0.35) }}>
            <Frame s={s} step={reduce ? STEPS.length : step} still={!!reduce} paused={!active} />
          </motion.div>
        </AnimatePresence>
      </div>
    </Stage>
  );
}
