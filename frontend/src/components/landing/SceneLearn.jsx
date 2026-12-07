// Scene: learn. The playbook as a small graph around the business. After a call ends, the call links in,
// a new lesson grows out of it (accent), and the lesson the call used gets stronger.
import { motion, AnimatePresence } from "motion/react";
import { ArrowUp, PhoneOff } from "lucide-react";
import { C, CARD, Stage, T, useTimeline } from "./scene";
import { useStrings } from "./shared";

// Beats (ms each). step: 0 centre · 1 countries · 2 companies, contacts, lessons · 3 call ended, call links in ·
// 4 new lesson + counter 21 -> 22 · 5 used lesson strengthens · 6 final (hold)
const STEPS = [500, 1100, 1400, 1300, 1600, 1500];

const STR = {
  en: {
    label: "The playbook graph: after a call with Sato at Ishigaki Denzai, a new lesson is added and the lesson the call used gets stronger. Lessons go from 21 to 22.",
    center: "Shenzhen Brightway Lighting", japan: "Japan", spain: "Spain", uae: "UAE",
    ishigaki: "Ishigaki Denzai", hokkaido: "Hokkaido Sasaki Shokai", nakamura: "Nakamura Corporation", sato: "Sato",
    saltoki: "Grupo Saltoki", truelux: "Truelux", call: "Call · Sato",
    lessonA: "Catalogue, test reports and PSE status in one email",
    lessonB: "Use the public inquiry address",
    lessonC: "Two time slots in the buyer's local time",
    ended: "Call ended", lessons: "Lessons", stronger: "Stronger", isNew: "New",
  },
  zh: {
    label: "经验图谱：与石垣电材佐藤的通话结束后，新增一条经验，通话中用上的那条经验被加强。经验从 21 条变成 22 条。",
    center: "深圳明途照明", japan: "日本", spain: "西班牙", uae: "阿联酋",
    ishigaki: "石垣电材", hokkaido: "北海道佐佐木商会", nakamura: "中村公司", sato: "佐藤",
    call: "通话 · 佐藤",
    lessonA: "目录、检测报告和 PSE 状态放在一封邮件里",
    lessonB: "用公司公开的咨询邮箱",
    lessonC: "按对方当地时间给两个时段",
    ended: "通话结束", lessons: "经验", stronger: "加强", isNew: "新",
  },
};

// Nodes: kind sets the look; `at` is the step it appears; label side: r(ight) l(eft) b(elow) a(bove)
const N = {
  center: { x: 450, y: 272, kind: "center", at: 0, side: "b" },
  japan: { x: 300, y: 214, kind: "country", at: 1, side: "a" },
  spain: { x: 622, y: 168, kind: "country", at: 1, side: "a" },
  uae: { x: 628, y: 382, kind: "country", at: 1, side: "r" },
  nakamura: { x: 352, y: 112, kind: "company", at: 2, side: "r" },
  hokkaido: { x: 150, y: 170, kind: "company", at: 2, side: "a" },
  ishigaki: { x: 178, y: 300, kind: "company", at: 2, side: "l" },
  sato: { x: 92, y: 368, kind: "contact", at: 2, side: "b" },
  saltoki: { x: 770, y: 108, kind: "company", at: 2, side: "b" },
  truelux: { x: 790, y: 446, kind: "company", at: 2, side: "b" },
  lessonA: { x: 352, y: 392, kind: "lesson", at: 2, side: "r", w: 190 },
  lessonC: { x: 705, y: 505, kind: "lesson", at: 2, side: "l", w: 170 },
  call: { x: 170, y: 452, kind: "call", at: 3, side: "l" },
  lessonB: { x: 262, y: 506, kind: "new", at: 4, side: "r", w: 220 },
};

// Unlabelled dots: the rest of the playbook (other lessons and contacts), each tied to a country
const DOTS = [
  [236, 120, "japan"], [404, 186, "japan"], [232, 236, "japan"], [690, 230, "spain"], [548, 108, "spain"],
  [520, 200, "spain"], [720, 330, "uae"], [590, 450, "uae"], [760, 370, "uae"], [260, 320, "japan"],
];

const EDGES = [
  ["center", "japan", 1], ["center", "spain", 1], ["center", "uae", 1],
  ["japan", "nakamura", 2], ["japan", "hokkaido", 2], ["japan", "ishigaki", 2], ["ishigaki", "sato", 2],
  ["spain", "saltoki", 2], ["uae", "truelux", 2], ["japan", "lessonA", 2], ["hokkaido", "lessonA", 2],
  ["uae", "lessonC", 2], ["truelux", "lessonC", 2],
  ["ishigaki", "call", 3],
  ["call", "lessonB", 4, "new"], ["ishigaki", "lessonB", 4, "new"],
  ["call", "lessonA", 5, "used"],
];

const ENTER = (reduce, on, from, to, delay) => ({
  initial: reduce ? false : from,
  animate: on ? to : from,
  transition: T(0.7, on ? delay : 0),
});

function Edge({ a, b, on, delay, reduce, tone }) {
  const color = tone === "new" ? C.seal : tone === "used" ? C.ink : C.faint;
  return (
    <motion.line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={color} strokeWidth={tone ? 1.5 : 1} strokeLinecap="round"
      strokeOpacity={tone === "used" ? 0.7 : tone === "new" ? 0.85 : 0.9}
      initial={reduce ? false : { pathLength: 0, opacity: 0 }}
      animate={on ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0 }}
      transition={{ pathLength: T(0.9, on ? delay : 0), opacity: T(0.3, on ? delay : 0) }} />
  );
}

function NodeMark({ n, on, delay, reduce, strong }) {
  const pop = ENTER(reduce, on, { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1 }, delay);
  const common = { cx: n.x, cy: n.y, ...pop };
  switch (n.kind) {
    case "center":
      return (
        <g>
          <motion.circle {...common} r={22} fill={C.white} stroke={C.line} strokeWidth={1} />
          <motion.circle {...common} r={13} fill={C.ink} />
        </g>
      );
    case "country":
      return <motion.circle {...common} r={9} fill={C.white} stroke={C.ink} strokeWidth={1.5} />;
    case "company":
      return <motion.circle {...common} r={6} fill={C.body} />;
    case "contact":
      return <motion.circle {...common} r={4.5} fill={C.mute} />;
    case "call":
      return <motion.circle {...common} r={6} fill={C.white} stroke={C.body} strokeWidth={1.5} strokeDasharray="2.5 2.5" />;
    case "new":
      return (
        <g>
          <motion.circle {...ENTER(reduce, on, { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1 }, delay)}
            cx={n.x} cy={n.y} r={16} fill={C.sealSoft} />
          <motion.circle {...common} r={8} fill={C.white} stroke={C.seal} strokeWidth={2.5} />
        </g>
      );
    default: // lesson: a ring whose thickness is its strength
      return (
        <g>
          {strong && !reduce && (
            <>
              <motion.circle cx={n.x} cy={n.y} r={9} fill="none" stroke={C.ink} strokeWidth={1}
                initial={{ scale: 1, opacity: 0.4 }} animate={{ scale: 3, opacity: 0 }}
                transition={{ duration: 1.4, ease: "easeOut", delay: 0.5 }} />
              <motion.circle cx={n.x} cy={n.y} r={9} fill="none" stroke={C.ink} strokeWidth={1}
                initial={{ scale: 1, opacity: 0.3 }} animate={{ scale: 3, opacity: 0 }}
                transition={{ duration: 1.4, ease: "easeOut", delay: 0.85 }} />
            </>
          )}
          <motion.circle {...common} r={8} fill={C.white} stroke={C.ink}
            style={{ strokeWidth: 1.5 }}
            animate={on ? { opacity: 1, scale: 1, strokeWidth: strong ? 4.5 : 1.5 } : { opacity: 0, scale: 0.5 }}
            transition={{ default: T(0.7, on && !strong ? delay : 0), strokeWidth: T(0.9, strong ? 0.5 : 0) }} />
        </g>
      );
  }
}

const OFF = { center: 36, country: 20, company: 16, contact: 14, call: 16, lesson: 18, new: 24 };

function Label({ n, text, on, delay, reduce, children }) {
  const d = OFF[n.kind];
  const pos = {
    r: { left: n.x + d, top: n.y, transform: "translateY(-50%)" },
    l: { left: n.x - d, top: n.y, transform: "translate(-100%, -50%)", textAlign: "right" },
    b: { left: n.x, top: n.y + d - 8, transform: "translateX(-50%)", textAlign: "center" },
    a: { left: n.x, top: n.y - d + 8, transform: "translate(-50%, -100%)", textAlign: "center" },
  }[n.side];
  const look = {
    center: { fontSize: 16, fontWeight: 600, color: C.ink, whiteSpace: "nowrap", letterSpacing: "-0.01em" },
    country: { fontSize: 15, fontWeight: 600, color: C.ink, whiteSpace: "nowrap" },
    company: { fontSize: 13.5, color: C.body, whiteSpace: "nowrap" },
    contact: { fontSize: 13, color: C.mute, whiteSpace: "nowrap" },
    call: { fontSize: 13, color: C.body, whiteSpace: "nowrap" },
    lesson: { fontSize: 13.5, lineHeight: 1.35, color: C.ink, width: n.w },
    new: { fontSize: 14, lineHeight: 1.35, color: C.seal, fontWeight: 500, width: n.w },
  }[n.kind];
  return (
    <div style={{ position: "absolute", ...pos }}>
      <motion.div {...ENTER(reduce, on, { opacity: 0, y: 6 }, { opacity: 1, y: 0 }, delay + 0.12)} style={look}>
        {text}{children}
      </motion.div>
    </div>
  );
}

const Tag = ({ on, reduce, delay, style, children }) => (
  <motion.span {...ENTER(reduce, on, { opacity: 0, scale: 0.9 }, { opacity: 1, scale: 1 }, delay)}
    style={{ display: "inline-flex", alignItems: "center", gap: 4, height: 22, padding: "0 8px", marginTop: 6, borderRadius: 999,
      fontSize: 12, fontWeight: 500, ...style }}>
    {children}
  </motion.span>
);

export default function SceneLearn({ active = true }) {
  const s = useStrings(STR);
  const { ref, step, run, reduce } = useTimeline(STEPS, { active });
  const at = (n) => step >= n;
  // stagger inside a beat, by reading order
  const order = {};
  Object.keys(N).forEach((k) => {
    const same = Object.keys(N).filter((j) => N[j].at === N[k].at);
    order[k] = same.indexOf(k);
  });
  const delayOf = (k) => (N[k].at === 0 ? 0.15 : order[k] * 0.07);

  return (
    <Stage label={s.label}>
      <div ref={ref} style={{ position: "absolute", inset: 0 }}>
        <div key={run} style={{ position: "absolute", inset: 0 }}>
          <svg width={900} height={560} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
            {/* edges under nodes */}
            {DOTS.map(([x, y, c], i) => (
              <Edge key={`d${i}`} a={N[c]} b={{ x, y }} on={at(2)} delay={0.25 + i * 0.04} reduce={reduce} />
            ))}
            {EDGES.map(([a, b, st, tone], i) => {
              const inBeat = EDGES.filter((e) => e[2] === st).indexOf(EDGES[i]);
              const delay = st === 5 ? 0.05 : st === 4 ? 0.1 + inBeat * 0.15 : inBeat * 0.07;
              return <Edge key={`${a}-${b}`} a={N[a]} b={N[b]} on={at(st)} delay={delay} reduce={reduce} tone={tone} />;
            })}
            {DOTS.map(([x, y], i) => (
              <motion.circle key={`p${i}`} cx={x} cy={y} r={3.2} fill={C.faint}
                {...ENTER(reduce, at(2), { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1 }, 0.55 + i * 0.04)} />
            ))}
            {Object.entries(N).map(([k, n]) => (
              <NodeMark key={k} n={n} on={at(n.at)} delay={delayOf(k) + (n.kind === "lesson" || n.kind === "new" ? 0.2 : 0)}
                reduce={reduce} strong={k === "lessonA" && at(5)} />
            ))}
          </svg>

          {Object.entries(N).map(([k, n]) => (
            <Label key={k} n={n} text={s[k]} on={at(n.at)} delay={delayOf(k)} reduce={reduce}>
              {k === "lessonA" && (
                <div><Tag on={at(5)} reduce={reduce} delay={0.7} style={{ background: C.white, border: `1px solid ${C.line}`, color: C.ink }}>
                  <ArrowUp strokeWidth={1.5} width={13} height={13} /> {s.stronger}</Tag></div>
              )}
              {k === "lessonB" && (
                <div><Tag on={at(4)} reduce={reduce} delay={0.6} style={{ background: C.sealSoft, color: C.seal }}>{s.isNew}</Tag></div>
              )}
            </Label>
          ))}

          {/* lessons counter */}
          <motion.div {...ENTER(reduce, at(2), { opacity: 0, y: -6 }, { opacity: 1, y: 0 }, 0.3)}
            style={{ ...CARD, position: "absolute", left: 40, top: 32, height: 44, padding: "0 16px", display: "flex", alignItems: "center",
              gap: 12, borderRadius: 12 }}>
            <span style={{ fontSize: 13.5, color: C.mute }}>{s.lessons}</span>
            <span style={{ position: "relative", display: "inline-block", width: 26, height: 26, overflow: "hidden",
              fontSize: 20, fontWeight: 600, lineHeight: "26px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.02em" }}>
              <AnimatePresence initial={false}>
                <motion.span key={at(4) ? 22 : 21} initial={{ y: 22, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
                  exit={{ y: -22, opacity: 0 }} transition={T(0.6, 0.1)}
                  style={{ position: "absolute", left: 0, top: 0, color: at(4) ? C.seal : C.ink }}>
                  {at(4) ? 22 : 21}
                </motion.span>
              </AnimatePresence>
            </span>
          </motion.div>

          {/* call ended */}
          <motion.div {...ENTER(reduce, at(3), { opacity: 0, y: -6 }, { opacity: 1, y: 0 }, 0)}
            style={{ ...CARD, position: "absolute", right: 40, top: 32, height: 44, padding: "0 16px", display: "flex",
              alignItems: "center", gap: 9, borderRadius: 12, fontSize: 13.5, color: C.ink, fontWeight: 500 }}>
            <PhoneOff strokeWidth={1.5} width={15} height={15} color={C.mute} /> {s.ended}
            <span style={{ color: C.faint }}>·</span>
            <span style={{ color: C.mute, fontWeight: 400 }}>{s.ishigaki}</span>
          </motion.div>
        </div>
      </div>
    </Stage>
  );
}
