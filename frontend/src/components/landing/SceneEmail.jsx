// Scene: "Write, approve, send". An email writes itself in Spanish while its Chinese twin fills in line by line; the
// owner approves (the accent moment) and the email flies out as sent; the buyer's reply comes back asking for a call,
// and the time resolves to both cities.
// Beats (ms): cards 400 · type 2500 · button 500 · approve 800 · send 800 · reply 900 · tag 500 · time 1000 · hold 2200 (≈ 9.6 s).
import { useEffect, useState } from "react";
import { AnimatePresence, animate, motion, useMotionValue, useTransform } from "motion/react";
import { Check, Clock, Languages, Phone, Reply, Send } from "lucide-react";
import { C, CARD, EASE, Stage, T, useTimeline } from "./scene";
import { useStrings } from "./shared";

const STEPS = [400, 2500, 500, 800, 800, 900, 500, 1000];
const B = { cards: 0, type: 1, button: 2, approve: 3, send: 4, reply: 5, tag: 6, time: 7 };
const FILL = { position: "absolute", left: 0, top: 0, width: "100%", height: "100%" };

// The email itself is content (Spanish to the buyer, Chinese for the owner) and stays the same in both UI languages
const ES = ["Paneles LED de 2700 K para hostelería", "Hola, le escribe Brightway Lighting.", "Fabricamos paneles LED de 2700 K,", "ideales para hoteles. ¿Hablamos?"];
const ZH = ["面向酒店业的 2700 K LED 面板", "您好，这里是 Brightway 照明。", "我们生产 2700 K 的 LED 面板，", "非常适合酒店。方便聊聊吗？"];
const ENDS = ES.reduce((acc, l) => [...acc, (acc[acc.length - 1] || 0) + l.length], []);
const TOTAL = ENDS[ENDS.length - 1];
const REPLY = "¿Podemos hablar el martes a las 10?";

// Layout (900 × 560)
const CW = 360;
const LEFT_X = 56;
const RIGHT_X = 484;
const CARD_Y = 104;
const PAD = 22;
const LINK_Y = CARD_Y + PAD + 49 + 12; // centre of the subject line

function useTyped(len, on, ms, paused) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!on || paused || n >= len) return undefined;
    const id = setTimeout(() => setN((k) => Math.min(len, k + 1)), ms);
    return () => clearTimeout(id);
  }, [on, paused, n, len, ms]);
  return n;
}

function Count({ from = 0, to, on, still, duration = 1, format = (v) => String(v) }) {
  const mv = useMotionValue(still ? to : from);
  const text = useTransform(mv, (v) => format(Math.round(v)));
  useEffect(() => {
    if (!on || still) return undefined;
    const c = animate(mv, to, { duration, ease: EASE });
    return () => c.stop();
  }, [on, still, to, duration, mv]);
  return <motion.span>{text}</motion.span>;
}

const Caret = () => (
  <motion.span style={{ display: "inline-block", width: 1.5, height: 17, background: C.ink, marginLeft: 1, verticalAlign: "-3px" }}
    animate={{ opacity: [1, 1, 0, 0] }} transition={{ duration: 1, repeat: Infinity, times: [0, 0.5, 0.55, 1], ease: "linear" }} />
);

const Chip = ({ children }) => (
  <span className="lp-mono" style={{ fontSize: 11, color: C.mute, border: `1px solid ${C.line}`, borderRadius: 6, padding: "2px 6px", lineHeight: 1.3 }}>
    {children}
  </span>
);

// Header row + hairline, shared by both email cards (fixed 49 px tall so the link line can find the subject)
const CardHead = ({ left, chip }) => (
  <>
    <div style={{ height: 20, display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: 13, color: C.mute, whiteSpace: "nowrap" }}>
      <span>{left}</span><Chip>{chip}</Chip>
    </div>
    <div style={{ height: 1, background: C.line, margin: "14px 0" }} />
  </>
);

const SUBJECT = { height: 24, lineHeight: "24px", fontSize: 16, fontWeight: 600, color: C.ink, letterSpacing: "-0.01em", whiteSpace: "nowrap" };
const BODY = { height: 26, lineHeight: "26px", fontSize: 14.5, color: C.body, whiteSpace: "nowrap" };

function Frame({ s, step, still, paused }) {
  const at = (k) => still || step >= k;
  const from = (v) => (still ? false : v);
  const typed = useTyped(TOTAL, at(B.type), 17, paused);
  const n = still || step >= B.button ? TOTAL : typed;
  const typing = !still && at(B.type) && n < TOTAL;
  const sent = at(B.send);
  const pressed = at(B.approve);
  const lineText = (i) => ES[i].slice(0, Math.max(0, Math.min(ES[i].length, n - (ENDS[i] - ES[i].length))));
  const caretOn = (i) => typing && n >= ENDS[i] - ES[i].length && n < ENDS[i];
  const zhOn = (i) => n >= ENDS[i];
  const flyEase = [0.55, 0, 0.8, 0.3];

  return (
    <>
      {/* 1. The Spanish email writes itself, then flies out once approved */}
      <motion.div initial={from({ opacity: 0, y: 12 })}
        animate={sent ? { opacity: 0, x: 560, y: 0 } : { opacity: 1, x: 0, y: 0 }}
        transition={sent ? { x: { duration: 0.8, ease: flyEase, delay: 0.12 }, opacity: { duration: 0.3, delay: 0.62 } } : T(0.6)}
        style={{ ...CARD, boxSizing: "border-box", position: "absolute", left: LEFT_X, top: CARD_Y, width: CW, padding: PAD, zIndex: 2 }}>
        <CardHead left={<>{s.to} <span style={{ color: C.ink }}>Grupo Saltoki</span></>} chip="ES" />
        <div style={SUBJECT}>{lineText(0)}{caretOn(0) && <Caret />}</div>
        <div style={{ height: 14 }} />
        {[1, 2, 3].map((i) => <div key={i} style={BODY}>{lineText(i)}{caretOn(i) && <Caret />}</div>)}
        <motion.div initial={from({ opacity: 0, scale: 0.9 })} animate={sent ? { opacity: 1, scale: 1 } : { opacity: 0, scale: 0.9 }}
          transition={T(0.3)}
          style={{ position: "absolute", top: 18, right: 18, display: "flex", alignItems: "center", gap: 5, fontSize: 12, fontWeight: 550,
            color: C.white, background: C.ink, borderRadius: 999, padding: "3px 10px" }}>
          <Check size={12} strokeWidth={2} /> {s.sent}
        </motion.div>
      </motion.div>

      {/* The thin drawn link between the two cards */}
      <motion.div initial={from({ opacity: 0 })} animate={{ opacity: sent ? 0 : 1 }} transition={T(sent ? 0.25 : 0.4)}
        style={{ position: "absolute", left: 0, top: 0, width: 900, height: 560, pointerEvents: "none" }}>
        <svg width={900} height={560} style={{ position: "absolute", left: 0, top: 0 }}>
          <motion.path d={`M${LEFT_X + CW + 1} ${LINK_Y} H${RIGHT_X - 1}`} stroke={C.faint} strokeWidth={1.25} fill="none"
            initial={from({ pathLength: 0 })} animate={{ pathLength: at(B.type) ? 1 : 0 }} transition={T(0.8, 0.2)} />
          <circle cx={LEFT_X + CW + 1} cy={LINK_Y} r={2.5} fill={C.faint} />
          <motion.circle cx={RIGHT_X - 1} cy={LINK_Y} r={2.5} fill={C.faint}
            initial={from({ opacity: 0 })} animate={{ opacity: at(B.type) ? 1 : 0 }} transition={T(0.3, 0.9)} />
        </svg>
        <motion.span initial={from({ opacity: 0, scale: 0.9 })} animate={at(B.type) ? { opacity: 1, scale: 1 } : { opacity: 0, scale: 0.9 }}
          transition={T(0.5, 0.5)}
          style={{ position: "absolute", left: (LEFT_X + CW + RIGHT_X) / 2 - 14, top: LINK_Y - 14, width: 28, height: 28, borderRadius: 999,
            background: C.white, border: `1px solid ${C.line}`, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <Languages size={14} strokeWidth={1.5} color={C.body} />
        </motion.span>
      </motion.div>

      {/* 2. The Chinese twin fills in line by line, for the owner to read */}
      <motion.div initial={from({ opacity: 0, y: 12 })} animate={sent ? { opacity: 0, y: 8 } : { opacity: 1, y: 0 }}
        transition={sent ? T(0.3) : T(0.6, 0.1)}
        style={{ ...CARD, boxSizing: "border-box", position: "absolute", left: RIGHT_X, top: CARD_Y, width: CW, padding: PAD, background: C.white }}>
        <CardHead left={s.review} chip="中文" />
        {ZH.map((l, i) => (
          <motion.div key={l} initial={from({ opacity: 0, x: -6 })} animate={zhOn(i) ? { opacity: 1, x: 0 } : { opacity: 0, x: -6 }}
            transition={T(0.45)} style={{ ...(i === 0 ? SUBJECT : BODY), marginBottom: i === 0 ? 14 : 0 }}>
            {l}
          </motion.div>
        ))}
      </motion.div>

      {/* 3. The owner approves: the one accent moment */}
      <motion.div initial={from({ opacity: 0, y: 10 })} animate={at(B.button) && !sent ? { opacity: 1, y: 0 } : { opacity: 0, y: sent ? 0 : 10 }}
        transition={T(sent ? 0.3 : 0.55)}
        style={{ position: "absolute", left: 0, top: 362, width: 900, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
        <motion.div animate={{ scale: pressed && !still ? [1, 0.95, 1] : 1 }} transition={{ duration: 0.38, ease: EASE }}
          style={{ position: "relative", width: 220, height: 48, borderRadius: 999, border: `1px solid ${pressed ? C.seal : C.ink}`,
            background: C.white, overflow: "visible" }}>
          <motion.div initial={from({ opacity: 0 })} animate={{ opacity: pressed ? 1 : 0 }} transition={T(0.3)}
            style={{ position: "absolute", inset: -1, borderRadius: 999, background: C.seal }} />
          <motion.div initial={from({ opacity: 0, scale: 1 })} animate={pressed ? { opacity: [0.5, 0], scale: [1, 1.22] } : { opacity: 0, scale: 1 }}
            transition={{ duration: 0.8, ease: EASE }}
            style={{ position: "absolute", inset: -1, borderRadius: 999, border: `1.5px solid ${C.seal}` }} />
          <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <AnimatePresence mode="wait" initial={false}>
              <motion.span key={pressed ? "ok" : "go"} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
                transition={T(0.25)}
                style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 15, fontWeight: 550, color: pressed ? C.white : C.ink }}>
                {pressed ? <Check size={16} strokeWidth={2} /> : <Send size={15} strokeWidth={1.5} />}
                {pressed ? s.approved : s.approve}
              </motion.span>
            </AnimatePresence>
          </div>
        </motion.div>
        <span style={{ fontSize: 13, color: C.mute }}>{s.caption}</span>
      </motion.div>

      {/* 4. What stays: a quiet "sent" line */}
      <div style={{ position: "absolute", left: 0, top: 100, width: 900, display: "flex", justifyContent: "center" }}>
        <motion.div initial={from({ opacity: 0, y: 8 })} animate={sent ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }} transition={T(0.6, 0.75)}
          style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 13.5, color: C.mute, background: C.white,
            border: `1px solid ${C.line}`, borderRadius: 999, padding: "7px 16px 7px 8px", whiteSpace: "nowrap" }}>
          <span style={{ width: 20, height: 20, borderRadius: 999, background: C.ink, color: C.white, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <Check size={12} strokeWidth={2.2} />
          </span>
          <span style={{ color: C.ink, fontWeight: 550 }}>{s.sent}</span>
          <span>{ES[0]}</span>
        </motion.div>
      </div>

      {/* 5. The reply comes back from the right */}
      <div style={{ position: "absolute", left: 0, top: 172, width: 900, display: "flex", justifyContent: "center" }}>
        <motion.div initial={from({ opacity: 0, x: 420 })} animate={at(B.reply) ? { opacity: 1, x: 0 } : { opacity: 0, x: 420 }}
          transition={{ x: { duration: 0.9, ease: EASE }, opacity: { duration: 0.4, ease: EASE } }}
          style={{ ...CARD, boxSizing: "border-box", width: 540, padding: "22px 26px 24px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, height: 24, fontSize: 13.5, color: C.mute, whiteSpace: "nowrap" }}>
            <Reply size={15} strokeWidth={1.5} color={C.body} />
            <span style={{ color: C.ink, fontWeight: 600 }}>Grupo Saltoki</span>
            <span>· {s.spain}</span>
            <motion.span initial={from({ opacity: 0, x: 8 })} animate={at(B.tag) ? { opacity: 1, x: 0 } : { opacity: 0, x: 8 }} transition={T(0.5)}
              style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 6, fontSize: 12.5, fontWeight: 550, color: C.green,
                background: "#E7F2EC", borderRadius: 999, padding: "4px 10px" }}>
              <Phone size={12} strokeWidth={1.75} /> {s.wants}
            </motion.span>
          </div>
          <div style={{ fontSize: 25, color: C.ink, letterSpacing: "-0.015em", marginTop: 18, whiteSpace: "nowrap" }}>{REPLY}</div>
          <div style={{ fontSize: 15, color: C.mute, marginTop: 8 }}>{s.replyT}</div>
        </motion.div>
      </div>

      {/* 6. The time resolves for both cities */}
      <div style={{ position: "absolute", left: 0, top: 370, width: 900, display: "flex", justifyContent: "center" }}>
        <motion.div initial={from({ opacity: 0, y: 12 })} animate={at(B.time) ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }} transition={T(0.6)}
          style={{ ...CARD, boxSizing: "border-box", borderRadius: 999, height: 64, padding: "0 28px 0 20px", display: "flex", alignItems: "center", gap: 18 }}>
          <span style={{ width: 32, height: 32, borderRadius: 999, background: C.fog, display: "flex", alignItems: "center", justifyContent: "center" }}>
            <Clock size={16} strokeWidth={1.5} color={C.body} />
          </span>
          <TimeBlock time={`${s.tue} 10:00`} city={s.madrid} />
          <svg width={70} height={10} style={{ overflow: "visible" }}>
            <motion.path d="M2 5 H64" stroke={C.faint} strokeWidth={1.25} fill="none" strokeLinecap="round"
              initial={from({ pathLength: 0 })} animate={{ pathLength: at(B.time) ? 1 : 0 }} transition={T(0.6, 0.25)} />
            <motion.circle cx={66} cy={5} r={2.5} fill={C.faint} initial={from({ opacity: 0 })} animate={{ opacity: at(B.time) ? 1 : 0 }}
              transition={T(0.3, 0.7)} />
          </svg>
          <motion.div initial={from({ opacity: 0, x: -6 })} animate={at(B.time) ? { opacity: 1, x: 0 } : { opacity: 0, x: -6 }} transition={T(0.5, 0.45)}>
            <TimeBlock
              time={<>{s.tue} <Count from={10} to={17} on={at(B.time)} still={still} duration={0.9} format={(h) => `${String(h).padStart(2, "0")}:00`} /></>}
              city={s.shenzhen} />
          </motion.div>
        </motion.div>
      </div>
    </>
  );
}

const TimeBlock = ({ time, city }) => (
  <div style={{ lineHeight: 1.2, whiteSpace: "nowrap" }}>
    <div style={{ fontSize: 18, fontWeight: 600, color: C.ink, letterSpacing: "-0.01em", fontVariantNumeric: "tabular-nums" }}>{time}</div>
    <div style={{ fontSize: 12.5, color: C.mute, marginTop: 2 }}>{city}</div>
  </div>
);

export default function SceneEmail({ active = true }) {
  const s = useStrings({
    en: {
      label: "Txtit writes the email to Grupo Saltoki in Spanish and shows you the Chinese translation. Once you approve, it is sent; the buyer replies asking for a call on Tuesday at 10:00 Madrid time, which is 17:00 in Shenzhen.",
      to: "To",
      review: "For your review",
      approve: "Approve & send",
      approved: "Approved",
      caption: "Nothing is sent without your approval",
      sent: "Sent",
      spain: "Spain",
      wants: "Wants a call",
      replyT: "Can we talk on Tuesday at 10?",
      tue: "Tue",
      madrid: "Madrid",
      shenzhen: "Shenzhen",
    },
    zh: {
      label: "Txtit 用西班牙语给 Grupo Saltoki 写好邮件，并附上中文译文供你审阅。你批准后才发送；买家回复想在周二马德里时间 10:00 通话，即深圳时间 17:00。",
      to: "收件人",
      review: "中文译文 · 供你审阅",
      approve: "批准并发送",
      approved: "已批准",
      caption: "未经你批准，绝不发送",
      sent: "已发送",
      spain: "西班牙",
      wants: "希望通话",
      replyT: "我们周二 10 点可以通话吗？",
      tue: "周二",
      madrid: "马德里",
      shenzhen: "深圳",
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
