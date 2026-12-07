// "It learns from every call": the landing page's centrepiece. A coded explainer film (on the scene kit's Stage)
// tells the real story from the demo playbook: a buyer at Hokkaido Sasaki Shokai asks for the catalogue, test
// reports and PSE status; Txtit writes that down as a lesson; on a later call with a different buyer (Ishigaki
// Denzai, Sato) the lesson is carried into the call, used word for word, confirmed by the post-call check, and
// gets stronger. Beside the film, a chapter list highlights in sync; under it, three proof numbers (demo data).
import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Check } from "lucide-react";
import { C, CARD, EASE, Stage, T, useTimeline } from "./scene";
import { Container, useReveal, useStrings } from "./shared";

// ---------- timeline ----------
// ms per step. Steps: 0 call 1 opens · 1 buyer's request · 2 lesson lifts out · 3 lesson docks in the playbook ·
// 4 call 2 opens · 5 lesson carried into the call · 6 agent uses it · 7 post-call check · 8 stronger · 9 hold
const STEPS = [1400, 2000, 1900, 1900, 1400, 1700, 2000, 1300, 1900];
const HOLD = 2200; // useTimeline's pause on the finished frame before it loops
const beatOf = (step) => (step <= 1 ? 0 : step <= 3 ? 1 : step <= 5 ? 2 : step <= 7 ? 3 : 4);
export const LEARNING_BEAT_MS = [
  STEPS[0] + STEPS[1], STEPS[2] + STEPS[3], STEPS[4] + STEPS[5], STEPS[6] + STEPS[7], STEPS[8] + HOLD,
];
export const LEARNING_LOOP_MS = LEARNING_BEAT_MS.reduce((a, b) => a + b, 0);

// ---------- stage layout (900×560 design px) ----------
const CALL = { x: 36, y: 72, w: 400, h: 448 };
const PANEL = { x: 468, y: 72, w: 396, h: 336 };
const COUNT = { x: 468, y: 424, w: 396, h: 96 };
const N = {
  jp: [680, 246], hok: [570, 150], nak: [790, 150], ish: [790, 340], les: [580, 340], sato: [806, 388],
  d1: [850, 214], d2: [500, 222], d3: [680, 116], d4: [848, 286],
};
const PHRASE = [210, 352]; // centre of the highlighted words in call 1's buyer line
const LC = { w: 300, h: 160 }; // the lesson card that condenses out of the call
const LC_MID = [452, 258];
const CHIP_W = 178;
// lesson -> call 2 ("carried into this call"): a quadratic curve, sampled for the travelling dot
const CARRY = { p0: [548, 318], c: [478, 190], p2: [418, 221] };
const CARRY_D = `M ${CARRY.p0[0]} ${CARRY.p0[1]} Q ${CARRY.c[0]} ${CARRY.c[1]} ${CARRY.p2[0]} ${CARRY.p2[1]}`;
const CARRY_PTS = Array.from({ length: 17 }, (_, i) => {
  const t = i / 16;
  const a = (1 - t) * (1 - t);
  const b = 2 * (1 - t) * t;
  const c = t * t;
  return [a * CARRY.p0[0] + b * CARRY.c[0] + c * CARRY.p2[0], a * CARRY.p0[1] + b * CARRY.c[1] + c * CARRY.p2[1]];
});
// camera: gentle push-ins toward whatever the beat is about (scale, x, y per step)
const CAM = [
  [1.035, 18, 4], [1.035, 18, 4], [1.05, 0, -4], [1.035, -18, 0], [1.03, 16, 2],
  [1.02, 2, 0], [1.035, 18, 0], [1.03, 16, 0], [1, 0, 0], [1, 0, 0],
];
const WAVE = Array.from({ length: 46 }, (_, i) => 0.22 + 0.78 * Math.abs(Math.sin(i * 1.71) * Math.cos(i * 0.57 + 0.4)));

const JA = { fontFamily: "'Hiragino Sans','Hiragino Kaku Gothic ProN','Yu Gothic','Noto Sans JP','PingFang SC',sans-serif" };
const MONO = { fontFamily: "'Geist Mono Variable', ui-monospace, monospace" };

// ---------- strings ----------
const FILM = {
  en: {
    aria: "Animated explainer. On a call, a buyer at Hokkaido Sasaki Shokai asks for the catalogue, test reports and PSE status. Txtit writes this down as a lesson in its playbook. On a later call with a different buyer, Ishigaki Denzai, the agent uses the lesson, the post-call check confirms it, and the lesson gets stronger.",
    caps: ["Call 1 · Hokkaido Sasaki Shokai", "A lesson is written", "Call 2 · a different buyer", "Used", "Stronger"],
    agent: "Txtit · AI agent", buyer1: "Buyer · Kasai", buyer2: "Buyer · Sato",
    c1Name: "Hokkaido Sasaki Shokai", c1Sub: "Japan · Kasai Shinichi", call1: "Call 1",
    c2Name: "Ishigaki Denzai", c2Sub: "Japan · Sato", call2: "Call 2",
    live: "Live", ended: "Ended",
    openTr: "I'm Txtit, an AI assistant. This call is transcribed.",
    b1Tr: "For our internal review, please send the catalogue, test reports and PSE status together.",
    newLesson: "New lesson",
    lessonText: "Send Japanese lighting buyers the catalogue, test reports and PSE status in one email.",
    lessonFrom: "Learned on call 1 · Hokkaido Sasaki Shokai",
    playbook: "Playbook", japan: "Japan", hok: "Hokkaido Sasaki", nak: "Nakamura", ish: "Ishigaki Denzai", sato: "Sato",
    chip: "Catalogue · tests · PSE", strength: "Strength", taught: "taught", used: "used",
    inUse: "Carried into this call",
    b2Tr: "We'd like to see material on your downlights.",
    a2Tr: "I'll email you the catalogue, test reports and PSE mark status.",
    applied: "Lesson applied", check: "Confirmed by the post-call check",
    up: "Strength 2 → 3",
    cLessons: "Lessons", cApplied: "Applied", cConv: "Conversations",
  },
  zh: {
    aria: "动画说明：在一通电话里，北海道佐佐木商会的买家要求提供产品目录、测试报告和 PSE 认证情况。Txtit 把这件事写成一条经验，存进经验库。之后给另一位买家石垣电材打电话时，智能体用上了这条经验，通话后的核查确认了这一点，这条经验的强度随之提升。",
    caps: ["第 1 通 · 北海道佐佐木商会", "写下一条经验", "第 2 通 · 换一位买家", "用上了", "更可靠"],
    agent: "Txtit · AI 助手", buyer1: "买家 · 葛西", buyer2: "买家 · 佐藤",
    c1Name: "北海道佐佐木商会", c1Sub: "日本 · 葛西真一", call1: "第 1 通",
    c2Name: "石垣电材", c2Sub: "日本 · 佐藤", call2: "第 2 通",
    live: "通话中", ended: "已结束",
    openTr: "我是 AI 助手 Txtit，本次通话会被转写。",
    b1Tr: "我们内部评审需要，请把产品目录、测试报告和 PSE 认证情况一起发过来。",
    newLesson: "新经验",
    lessonText: "给日本照明买家发邮件时，把产品目录、测试报告和 PSE 认证情况放进同一封。",
    lessonFrom: "学自第 1 通 · 北海道佐佐木商会",
    playbook: "经验库", japan: "日本", hok: "北海道佐佐木", nak: "中村", ish: "石垣电材", sato: "佐藤",
    chip: "目录 · 测试报告 · PSE", strength: "强度", taught: "教会", used: "用上",
    inUse: "带进这通电话的经验",
    b2Tr: "我们想看看你们筒灯的资料。",
    a2Tr: "我会通过邮件把产品目录、测试报告和 PSE 标志情况发给您。",
    applied: "经验已用上", check: "通话后核查确认",
    up: "强度 2 → 3",
    cLessons: "经验", cApplied: "已用上", cConv: "对话",
  },
};

// ---------- small pieces ----------
const Speaker = ({ children }) => (
  <div style={{ ...MONO, fontSize: 11, letterSpacing: "0.06em", textTransform: "uppercase", color: C.mute, marginBottom: 5 }}>{children}</div>
);

// The words that matter: a marker sweeps behind them (kept on one line with inline-block)
const Marked = ({ on, delay = 0, reduce, children }) => (
  <motion.span
    initial={reduce ? false : { backgroundSize: "0% 100%", color: C.ink }}
    animate={on ? { backgroundSize: "100% 100%", color: "#B23517" } : { backgroundSize: "0% 100%", color: C.ink }}
    transition={reduce ? { duration: 0 } : T(0.7, delay)}
    style={{ display: "inline-block", backgroundImage: `linear-gradient(${C.sealSoft}, ${C.sealSoft})`, backgroundRepeat: "no-repeat",
      backgroundPosition: "0 0", borderRadius: 4, padding: "0 3px", margin: "0 -1px" }}
  >
    {children}
  </motion.span>
);

const Wave = ({ speaking, ended, reduce }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 4, height: 40 }}>
    {WAVE.map((h, i) => (
      <motion.span
        key={i}
        style={{ width: 3, height: 36, borderRadius: 2, background: speaking ? C.ink : C.faint, originY: 0.5, display: "block",
          transition: "background-color .4s" }}
        initial={false}
        animate={reduce || ended ? { scaleY: ended ? 0.08 : h * 0.55 } : speaking
          ? { scaleY: [h * 0.35, h, h * 0.5, h * 0.85, h * 0.35] } : { scaleY: [h * 0.12, h * 0.22, h * 0.12] }}
        transition={reduce ? { duration: 0 } : ended ? T(0.6) : { duration: speaking ? 1.1 + (i % 5) * 0.13 : 1.8 + (i % 4) * 0.2,
          repeat: Infinity, ease: "easeInOut" }}
      />
    ))}
  </div>
);

const CallHeader = ({ initials, name, sub, tag, ended, s }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
    <div style={{ width: 38, height: 38, borderRadius: 999, background: C.fog, color: C.ink, display: "flex", alignItems: "center",
      justifyContent: "center", fontSize: 13, fontWeight: 600, letterSpacing: "0.02em" }}>{initials}</div>
    <div style={{ flex: 1, minWidth: 0 }}>
      <div style={{ fontSize: 16, fontWeight: 600, color: C.ink, letterSpacing: "-0.01em", whiteSpace: "nowrap" }}>{name}</div>
      <div style={{ fontSize: 13, color: C.mute, marginTop: 1 }}>{sub}</div>
    </div>
    <div style={{ display: "flex", alignItems: "center", gap: 6, height: 24, padding: "0 9px", borderRadius: 999, border: `1px solid ${C.line}`,
      ...MONO, fontSize: 11, letterSpacing: "0.04em", color: C.body, textTransform: "uppercase" }}>
      <span style={{ width: 6, height: 6, borderRadius: 9, background: ended ? C.faint : C.ink }} className={ended ? "" : "lp-dot"} />
      {ended ? s.ended : s.live} · {tag}
    </div>
  </div>
);

const Line = ({ show, delay = 0, who, ja, tr, size = 16, reduce }) => (
  <motion.div
    initial={reduce ? false : { opacity: 0, y: 10 }}
    animate={show ? { opacity: 1, y: 0 } : { opacity: 0, y: 10 }}
    transition={reduce ? { duration: 0 } : T(0.6, delay)}
  >
    <Speaker>{who}</Speaker>
    <div style={{ ...JA, fontSize: size, lineHeight: 1.55, color: C.ink }}>{ja}</div>
    <div style={{ fontSize: 13, lineHeight: 1.45, color: C.mute, marginTop: 4 }}>{tr}</div>
  </motion.div>
);

// A node in the playbook graph, centred on (x, y)
const Node = ({ at, kind, children, active, show = true, delay = 0, reduce }) => {
  const base = {
    country: { background: C.ink, color: C.white, height: 30, padding: "0 14px", fontSize: 13, fontWeight: 600 },
    company: { background: C.white, color: C.ink, height: 30, padding: "0 13px", fontSize: 13, fontWeight: 500, border: `1px solid ${C.line}` },
    person: { background: C.fog, color: C.body, height: 24, padding: "0 10px", fontSize: 12, fontWeight: 500 },
  }[kind];
  return (
    <div style={{ position: "absolute", left: at[0], top: at[1], transform: "translate(-50%,-50%)" }}>
      <motion.div
        initial={reduce ? false : show ? false : { opacity: 0, scale: 0.85 }}
        animate={{ opacity: show ? 1 : 0, scale: show ? 1 : 0.85,
          boxShadow: active ? `0 0 0 1.5px ${C.ink}, 0 6px 16px -8px rgba(39,41,45,.35)` : "0 0 0 0px rgba(39,41,45,0), 0 1px 2px rgba(39,41,45,.06)" }}
        transition={reduce ? { duration: 0 } : T(0.6, delay)}
        style={{ ...base, display: "flex", alignItems: "center", borderRadius: 999, whiteSpace: "nowrap", letterSpacing: "-0.005em" }}
      >
        {children}
      </motion.div>
    </div>
  );
};

const Dot = ({ at }) => (
  <div style={{ position: "absolute", left: at[0] - 5, top: at[1] - 5, width: 10, height: 10, borderRadius: 9, background: C.white,
    border: `1.5px solid ${C.faint}` }} />
);

const Meter = ({ value, reduce, delay = 0 }) => (
  <div style={{ display: "flex", gap: 3 }}>
    {[0, 1, 2, 3, 4].map((i) => (
      <motion.span
        key={i}
        initial={false}
        animate={{ backgroundColor: i < value ? C.seal : C.line }}
        transition={reduce ? { duration: 0 } : T(0.5, i === value - 1 ? delay : 0)}
        style={{ display: "block", width: 12, height: 5, borderRadius: 2 }}
      />
    ))}
  </div>
);

// Number that rolls to its new value
const Roll = ({ v, reduce }) => (
  <span style={{ position: "relative", display: "inline-flex", overflow: "hidden", height: 34, alignItems: "center" }}>
    <AnimatePresence initial={false} mode="popLayout">
      <motion.span
        key={v}
        initial={{ y: 26, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        exit={{ y: -26, opacity: 0 }}
        transition={reduce ? { duration: 0 } : T(0.55)}
        style={{ display: "inline-block" }}
      >
        {v}
      </motion.span>
    </AnimatePresence>
  </span>
);

const Counter = ({ label, v, bumped, reduce, first }) => (
  <div style={{ flex: 1, padding: "16px 18px", borderLeft: first ? "none" : `1px solid ${C.line}` }}>
    <div style={{ fontSize: 12.5, color: C.mute }}>{label}</div>
    <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 6 }}>
      <span style={{ fontSize: 28, fontWeight: 600, color: C.ink, letterSpacing: "-0.03em", fontVariantNumeric: "tabular-nums" }}>
        <Roll v={v} reduce={reduce} />
      </span>
      <AnimatePresence>
        {bumped && !reduce && (
          <motion.span
            key="b"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: [0, 1, 1, 0], y: [6, 0, 0, -4] }}
            transition={{ duration: 1.8, times: [0, 0.2, 0.75, 1], ease: EASE }}
            style={{ ...MONO, fontSize: 12, color: C.mute }}
          >
            +1
          </motion.span>
        )}
      </AnimatePresence>
    </div>
  </div>
);

// ---------- the scene ----------
function Scene({ step, reduce, s, showCaption }) {
  const tt = (d, delay = 0) => (reduce ? { duration: 0 } : T(d, delay));
  const beat = beatOf(step);
  const call2 = step >= 4;
  const cam = CAM[Math.min(step, CAM.length - 1)];

  const edges = [
    ["jp", "hok"], ["jp", "nak"], ["jp", "ish"], ["hok", "d2"], ["nak", "d1"], ["jp", "d3"], ["ish", "d4"],
  ];
  const line = (a, b) => `M ${N[a][0]} ${N[a][1]} L ${N[b][0]} ${N[b][1]}`;
  const draw = (on, delay = 0, d = 0.9) => ({
    initial: reduce ? false : { pathLength: 0, opacity: 0 },
    animate: on ? { pathLength: 1, opacity: 1 } : { pathLength: 0, opacity: 0 },
    transition: reduce ? { duration: 0 } : { pathLength: { duration: d, delay, ease: EASE }, opacity: { duration: 0.2, delay } },
  });

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      {/* HUD: chapter caption + progress segments (stays put while the camera moves) */}
      {showCaption && (
        <div style={{ position: "absolute", left: 36, top: 24, height: 28, display: "flex", alignItems: "center", gap: 12, zIndex: 5 }}>
          <span style={{ ...MONO, fontSize: 12, color: C.mute, letterSpacing: "0.06em" }}>{`0${beat + 1}`}</span>
          <AnimatePresence mode="wait" initial={false}>
            <motion.span key={beat} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
              transition={tt(0.4)} style={{ fontSize: 15, fontWeight: 500, color: C.ink, letterSpacing: "-0.01em" }}>
              {s.caps[beat]}
            </motion.span>
          </AnimatePresence>
        </div>
      )}
      <div style={{ position: "absolute", right: 36, top: 36, display: "flex", gap: 6, zIndex: 5 }}>
        {LEARNING_BEAT_MS.map((ms, i) => (
          <span key={i} style={{ position: "relative", width: 34, height: 3, borderRadius: 2, background: C.line, overflow: "hidden" }}>
            <motion.span
              initial={false}
              animate={{ scaleX: i < beat || reduce ? 1 : i === beat ? 1 : 0 }}
              transition={i === beat && !reduce ? { duration: ms / 1000, ease: "linear" } : { duration: 0 }}
              style={{ position: "absolute", inset: 0, background: C.ink, originX: 0, display: "block", scaleX: 0 }}
            />
          </span>
        ))}
      </div>

      {/* camera */}
      <motion.div
        style={{ position: "absolute", inset: 0, transformOrigin: "50% 55%" }}
        initial={false}
        animate={{ scale: cam[0], x: cam[1], y: cam[2] }}
        transition={reduce ? { duration: 0 } : { duration: 1.4, ease: EASE }}
      >
        {/* ---- the call ---- */}
        <motion.div style={{ position: "absolute", inset: 0 }} initial={false}
          animate={{ opacity: step === 2 ? 0.38 : step === 3 ? 0.6 : 1 }} transition={tt(0.6)}>
          <AnimatePresence initial={!reduce}>
            {!call2 ? (
              <motion.div key="c1" style={{ ...CARD, position: "absolute", left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h, padding: 20 }}
                initial={{ opacity: 0, y: 16, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, x: -28, scale: 0.97 }} transition={tt(0.7)}>
                <CallHeader initials="HS" name={s.c1Name} sub={s.c1Sub} tag={s.call1} s={s} />
                <div style={{ height: 1, background: C.line, margin: "14px -20px 10px" }} />
                <Wave speaking={step === 1} reduce={reduce} />
                <div style={{ display: "flex", flexDirection: "column", gap: 18, marginTop: 18 }}>
                  <Line show delay={0.45} who={s.agent} size={14} reduce={reduce}
                    ja="AIアシスタントのTxtitと申します。この通話は文字起こしされます。" tr={s.openTr} />
                  <Line show={step >= 1} delay={0.1} who={s.buyer1} reduce={reduce}
                    ja={<>社内検討用に、<Marked on={step >= 2} reduce={reduce}>カタログと試験報告書、PSEの状況</Marked>を<br />まとめて送ってください。</>}
                    tr={s.b1Tr} />
                </div>
              </motion.div>
            ) : (
              <motion.div key="c2" style={{ ...CARD, position: "absolute", left: CALL.x, top: CALL.y, width: CALL.w, height: CALL.h, padding: 20 }}
                initial={{ opacity: 0, x: 28, scale: 0.98 }} animate={{ opacity: 1, x: 0, scale: 1 }}
                exit={{ opacity: 0 }} transition={tt(0.7, 0.15)}>
                <CallHeader initials="ID" name={s.c2Name} sub={s.c2Sub} tag={s.call2} ended={step >= 7} s={s} />
                <div style={{ height: 1, background: C.line, margin: "14px -20px 10px" }} />
                <Wave speaking={step === 4 || step === 6} ended={step >= 7} reduce={reduce} />
                <div style={{ display: "flex", flexDirection: "column", gap: 14, marginTop: 14 }}>
                  {/* the lesson, arrived in the call's context */}
                  <motion.div
                    initial={reduce ? false : { opacity: 0, x: 12 }}
                    animate={step >= 5 ? { opacity: 1, x: 0 } : { opacity: 0, x: 12 }}
                    transition={tt(0.5, step === 5 ? 1.25 : 0)}
                    style={{ display: "flex", alignItems: "center", gap: 9, height: 32, padding: "0 12px", borderRadius: 9,
                      border: `1px solid ${C.seal}`, background: C.white }}>
                    <span style={{ width: 7, height: 7, borderRadius: 9, background: C.seal, flex: "none" }} />
                    <span style={{ fontSize: 12, color: C.seal, fontWeight: 500, whiteSpace: "nowrap" }}>{s.inUse}</span>
                    <span style={{ fontSize: 12.5, color: C.ink, fontWeight: 500, whiteSpace: "nowrap", marginLeft: "auto" }}>{s.chip}</span>
                  </motion.div>
                  <Line show delay={0.7} who={s.buyer2} reduce={reduce} ja="ダウンライトの資料を見たいのですが。" tr={s.b2Tr} />
                  <Line show={step >= 6} delay={0.1} who={s.agent} reduce={reduce}
                    ja={<><Marked on={step >= 6} delay={0.75} reduce={reduce}>カタログと試験報告書、PSEマークの状況</Marked>をメールでお送りします。</>}
                    tr={s.a2Tr} />
                </div>
                {/* evidence */}
                <motion.div
                  initial={reduce ? false : { opacity: 0, y: 8 }}
                  animate={step >= 7 ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }}
                  transition={tt(0.55, 0.25)}
                  style={{ position: "absolute", left: 20, right: 20, bottom: 18, display: "flex", alignItems: "center", gap: 10 }}>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 6, height: 28, padding: "0 11px 0 9px", borderRadius: 999,
                    background: C.sealSoft, color: "#B23517", fontSize: 13, fontWeight: 600 }}>
                    <Check size={14} strokeWidth={2.2} /> {s.applied}
                  </span>
                  <span style={{ fontSize: 12.5, color: C.mute }}>{s.check}</span>
                </motion.div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>

        {/* ---- the playbook ---- */}
        <motion.div style={{ position: "absolute", inset: 0 }} initial={false}
          animate={{ opacity: step === 2 ? 0.45 : 1 }} transition={tt(0.6)}>
          <div style={{ ...CARD, position: "absolute", left: PANEL.x, top: PANEL.y, width: PANEL.w, height: PANEL.h }}>
            <div style={{ position: "absolute", left: 18, top: 16, fontSize: 13, fontWeight: 600, color: C.ink }}>{s.playbook}</div>
          </div>
          <div style={{ ...CARD, position: "absolute", left: COUNT.x, top: COUNT.y, width: COUNT.w, height: COUNT.h, display: "flex" }}>
            <Counter first label={s.cLessons} v={step >= 3 ? 22 : 21} bumped={step === 3} reduce={reduce} />
            <Counter label={s.cApplied} v={step >= 8 ? 9 : 8} bumped={step === 8} reduce={reduce} />
            <Counter label={s.cConv} v={step >= 8 ? 7 : 6} bumped={step === 8} reduce={reduce} />
          </div>

          {/* edges */}
          <svg width="900" height="560" viewBox="0 0 900 560" style={{ position: "absolute", inset: 0, overflow: "visible" }}>
            {edges.map(([a, b]) => <path key={a + b} d={line(a, b)} stroke="#D3D7DC" strokeWidth="1.25" fill="none" />)}
            <motion.path d={line("jp", "les")} stroke="#D3D7DC" strokeWidth="1.25" fill="none" {...draw(step >= 3, 0.75)} />
            <motion.path d={line("hok", "les")} stroke={C.faint} strokeWidth="1.25" strokeDasharray="3 4" fill="none"
              initial={reduce ? false : { opacity: 0 }} animate={{ opacity: step >= 3 ? 1 : 0 }} transition={tt(0.6, 0.9)} />
            <motion.path d={line("les", "ish")} stroke={C.seal} strokeWidth="1.5" fill="none" {...draw(step >= 5, 0.2, 0.7)} />
            <motion.path d={line("ish", "sato")} stroke="#D3D7DC" strokeWidth="1.25" fill="none" {...draw(step >= 8, 0.5, 0.5)} />
          </svg>
          {/* edge labels */}
          <motion.div initial={reduce ? false : { opacity: 0 }} animate={{ opacity: step >= 3 ? 1 : 0 }} transition={tt(0.4, 1.2)}
            style={{ position: "absolute", left: 582, top: 236, ...MONO, fontSize: 10.5, color: C.mute, letterSpacing: "0.04em" }}>{s.taught}</motion.div>
          <motion.div initial={reduce ? false : { opacity: 0 }} animate={{ opacity: step >= 5 ? 1 : 0 }} transition={tt(0.4, 0.6)}
            style={{ position: "absolute", left: 682, top: 344, ...MONO, fontSize: 10.5, color: C.seal, letterSpacing: "0.04em" }}>{s.used}</motion.div>

          {/* nodes */}
          {["d1", "d2", "d3", "d4"].map((d) => <Dot key={d} at={N[d]} />)}
          <Node at={N.jp} kind="country" reduce={reduce}>{s.japan}</Node>
          <Node at={N.hok} kind="company" active={step <= 3} reduce={reduce}>{s.hok}</Node>
          <Node at={N.nak} kind="company" reduce={reduce}>{s.nak}</Node>
          <Node at={N.ish} kind="company" active={step >= 4} reduce={reduce}>{s.ish}</Node>
          <Node at={N.sato} kind="person" show={step >= 8} delay={0.75} reduce={reduce}>{s.sato}</Node>

          {/* the new lesson, docked */}
          <div style={{ position: "absolute", left: N.les[0], top: N.les[1], transform: "translate(-50%,-50%)" }}>
            <motion.div
              initial={reduce ? false : { opacity: 0, scale: 0.9 }}
              animate={step >= 3
                ? { opacity: 1, scale: step >= 8 ? 1.04 : 1, boxShadow: step === 5 || step === 6 ? `0 0 0 5px ${C.sealSoft}` : `0 0 0 0px ${C.sealSoft}` }
                : { opacity: 0, scale: 0.9 }}
              transition={tt(0.6, step === 3 ? 0.62 : 0)}
              style={{ width: CHIP_W, padding: "8px 12px 9px", borderRadius: 12, background: C.white, border: `1.5px solid ${C.seal}` }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 13, fontWeight: 600, color: C.ink, whiteSpace: "nowrap" }}>
                <span style={{ width: 7, height: 7, borderRadius: 9, background: C.seal, flex: "none" }} />{s.chip}
              </div>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 6 }}>
                <span style={{ fontSize: 11.5, color: C.mute }}>{s.strength}</span>
                <Meter value={step >= 8 ? 3 : 2} delay={0.35} reduce={reduce} />
              </div>
            </motion.div>
            {/* docking ring */}
            {!reduce && step === 3 && (
              <motion.div initial={{ opacity: 0.55, scale: 1 }} animate={{ opacity: 0, scale: 1.35 }}
                transition={{ duration: 1.1, delay: 0.8, ease: EASE }}
                style={{ position: "absolute", inset: 0, borderRadius: 14, border: `1.5px solid ${C.seal}` }} />
            )}
          </div>
          {/* "strength 2 → 3" */}
          <motion.div initial={reduce ? false : { opacity: 0, y: 6 }} animate={step >= 8 ? { opacity: 1, y: 0 } : { opacity: 0, y: 6 }}
            transition={tt(0.5, 0.3)}
            style={{ position: "absolute", left: N.les[0] - 52, top: N.les[1] + 34, height: 22, padding: "0 9px", borderRadius: 999,
              display: "flex", alignItems: "center", background: C.sealSoft, color: "#B23517", fontSize: 11.5, fontWeight: 600, whiteSpace: "nowrap" }}>
            {s.up}
          </motion.div>
        </motion.div>

        {/* ---- carried into the call ---- */}
        <svg width="900" height="560" viewBox="0 0 900 560" style={{ position: "absolute", inset: 0, overflow: "visible", pointerEvents: "none" }}>
          <motion.path d={CARRY_D} stroke={C.seal} strokeWidth="1.5" strokeDasharray="1 0" fill="none"
            initial={reduce ? false : { pathLength: 0, opacity: 0 }}
            animate={step >= 5 ? { pathLength: 1, opacity: step >= 8 ? 0.45 : 1 } : { pathLength: 0, opacity: 0 }}
            transition={reduce ? { duration: 0 } : { pathLength: { duration: 1.05, delay: 0.25, ease: EASE }, opacity: { duration: 0.4, delay: step >= 8 ? 0 : 0.25 } }} />
          <circle cx={CARRY.p2[0]} cy={CARRY.p2[1]} r="3" fill={step >= 5 ? C.seal : "transparent"} />
        </svg>
        {!reduce && step === 5 && (
          <motion.div
            initial={{ x: CARRY_PTS[0][0] - 6, y: CARRY_PTS[0][1] - 6, opacity: 0 }}
            animate={{ x: CARRY_PTS.map((p) => p[0] - 6), y: CARRY_PTS.map((p) => p[1] - 6), opacity: [0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0] }}
            transition={{ duration: 1.05, delay: 0.25, ease: EASE }}
            style={{ position: "absolute", left: 0, top: 0, width: 12, height: 12, borderRadius: 9, background: C.seal,
              boxShadow: `0 0 0 4px ${C.sealSoft}` }} />
        )}

        {/* ---- the lesson card: lifts out of call 1, condenses, docks in the playbook ---- */}
        {!reduce && (
          <motion.div
            initial={{ opacity: 0, x: PHRASE[0] - LC.w / 2, y: PHRASE[1] - LC.h / 2, scale: 0.3 }}
            animate={step < 2
              ? { opacity: 0, x: PHRASE[0] - LC.w / 2, y: PHRASE[1] - LC.h / 2, scale: 0.3 }
              : step === 2
                ? { opacity: [0, 1, 1], x: [PHRASE[0] - LC.w / 2, PHRASE[0] - LC.w / 2, LC_MID[0] - LC.w / 2],
                  y: [PHRASE[1] - LC.h / 2, PHRASE[1] - LC.h / 2 - 34, LC_MID[1] - LC.h / 2], scale: [0.3, 0.34, 1] }
                : { opacity: [1, 1, 0], x: N.les[0] - LC.w / 2, y: N.les[1] - LC.h / 2, scale: CHIP_W / LC.w }}
            transition={step === 2 ? { duration: 1.35, times: [0, 0.32, 1], ease: EASE }
              : step === 3 ? { duration: 0.95, ease: EASE, opacity: { duration: 0.95, times: [0, 0.7, 1] } } : { duration: 0 }}
            style={{ ...CARD, position: "absolute", left: 0, top: 0, width: LC.w, height: LC.h, padding: "14px 16px",
              boxShadow: "0 1px 2px rgba(39,41,45,0.06), 0 24px 48px -20px rgba(39,41,45,0.35)", border: `1.5px solid ${C.seal}`, zIndex: 4 }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 12, fontWeight: 600, color: C.seal }}>
                <span style={{ width: 7, height: 7, borderRadius: 9, background: C.seal }} />{s.newLesson}
              </span>
              <span style={{ fontSize: 11.5, color: C.body, background: C.fog, borderRadius: 999, padding: "2px 8px" }}>{s.japan}</span>
            </div>
            <motion.div initial={{ opacity: 0, y: 4 }} animate={step >= 2 ? { opacity: 1, y: 0 } : { opacity: 0, y: 4 }}
              transition={{ duration: 0.5, delay: step === 2 ? 0.75 : 0, ease: EASE }}
              style={{ fontSize: 16, lineHeight: 1.4, fontWeight: 500, color: C.ink, marginTop: 10, letterSpacing: "-0.01em" }}>
              {s.lessonText}
            </motion.div>
            <div style={{ position: "absolute", left: 16, bottom: 12, fontSize: 11.5, color: C.mute }}>{s.lessonFrom}</div>
          </motion.div>
        )}
      </motion.div>
    </div>
  );
}

// The film alone (reusable). onBeat(beat 0..4, run, reduce) fires as the chapters change.
export function LearningFilm({ onBeat, showCaption = true, className = "" }) {
  const s = useStrings(FILM);
  const { ref, step, run, reduce } = useTimeline(STEPS);
  const beat = beatOf(step);
  useEffect(() => { onBeat?.(beat, run, reduce); }, [beat, run, reduce, onBeat]);
  return (
    <Stage label={s.aria} className={className}>
      <div ref={ref} style={{ position: "absolute", inset: 0 }}>
        <Scene key={run} step={step} reduce={reduce} s={s} showCaption={showCaption} />
      </div>
    </Stage>
  );
}

// ---------- the section ----------
const SECTION = {
  en: {
    eyebrow: "Learns over time",
    title: "It learns from every call.",
    sub: "What one buyer teaches, the next call uses.",
    chapters: "What you're seeing",
    beats: [
      { t: "Call 1 · Hokkaido Sasaki Shokai", d: "For an internal review, the buyer needs the catalogue, test reports and PSE status." },
      { t: "A lesson is written", d: "The request becomes a rule in the playbook, filed under Japan." },
      { t: "Call 2 · Ishigaki Denzai", d: "A different buyer. The lesson is carried into the call." },
      { t: "Used", d: "The agent offers all three up front. The post-call check confirms it." },
      { t: "Stronger", d: "The lesson's strength goes up, and the playbook grows." },
    ],
    stats: [
      { n: "22", l: "lessons" },
      { n: "9", l: "applied on later calls" },
      { n: "3", l: "countries" },
    ],
    note: "From the demo company's playbook. Demo data.",
  },
  zh: {
    eyebrow: "越用越会",
    title: "每通电话，都让它更会卖。",
    sub: "一位买家教会它的，下一通电话就用上。",
    chapters: "画面说明",
    beats: [
      { t: "第 1 通 · 北海道佐佐木商会", d: "买家要做内部评审，需要产品目录、测试报告和 PSE 认证情况。" },
      { t: "写下一条经验", d: "这个需求变成经验库里的一条规则，归在「日本」下面。" },
      { t: "第 2 通 · 石垣电材", d: "换了一位买家，这条经验被带进通话。" },
      { t: "用上了", d: "智能体主动提出三样都发，通话后的核查确认了这一点。" },
      { t: "更可靠", d: "这条经验的强度提升，经验库也长大了一点。" },
    ],
    stats: [
      { n: "22", l: "条经验" },
      { n: "9", l: "次在之后的电话里用上" },
      { n: "3", l: "个国家" },
    ],
    note: "数据来自演示公司的经验库，仅作演示。",
  },
};

export default function Learning() {
  const s = useStrings(SECTION);
  const revealRef = useReveal();
  const [now, setNow] = useState({ beat: 0, run: 0, reduce: false });
  const onBeat = useCallback((beat, run, reduce) => setNow({ beat, run, reduce }), []);

  return (
    <section id="learning" ref={revealRef} data-testid="learning" className="scroll-mt-24 bg-fog py-24 md:py-32">
      <Container>
        <div className="lp-reveal">
          <p className="text-[18px] font-medium tracking-[-0.01em] text-[rgb(99,109,122)]">{s.eyebrow}</p>
          <h2 className="mt-2 max-w-[760px] text-balance text-[32px] font-medium leading-[1.08] tracking-[-0.03em] text-ink md:text-[48px]">{s.title}</h2>
          <p className="mt-4 max-w-[560px] text-[17px] leading-relaxed text-body md:text-[19px]">{s.sub}</p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-8 lg:mt-16 lg:grid-cols-12 lg:gap-12">
          <div className="lp-reveal lg:col-span-8">
            <div className="overflow-hidden rounded-2xl border border-[rgb(222,226,230)] bg-white shadow-[0_1px_2px_rgba(39,41,45,0.04),0_24px_60px_-32px_rgba(39,41,45,0.28)]">
              <LearningFilm onBeat={onBeat} showCaption={false} />
            </div>
          </div>

          <div className="lp-reveal flex flex-col justify-center lg:col-span-4">
            <p className="lp-mono text-[12px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]">{s.chapters}</p>
            <ol className="mt-4 border-t border-[rgb(222,226,230)]">
              {s.beats.map((b, i) => {
                const on = i === now.beat;
                return (
                  <li key={i} aria-current={on ? "step" : undefined}
                    className={`relative border-b border-[rgb(222,226,230)] py-4 transition-opacity duration-500 motion-reduce:transition-none ${on || now.reduce ? "opacity-100" : "opacity-[0.45]"}`}>
                    <div className="flex items-baseline gap-3">
                      <span className={`lp-mono text-[12px] tracking-[0.06em] ${on ? "text-ink" : "text-[rgb(99,109,122)]"}`}>{`0${i + 1}`}</span>
                      <span className={`text-[17px] tracking-[-0.01em] text-ink ${on ? "font-medium" : "font-normal"}`}>{b.t}</span>
                    </div>
                    <p className="mt-1.5 pl-[30px] text-[14.5px] leading-relaxed text-body">{b.d}</p>
                    {/* progress for the playing chapter */}
                    {on && !now.reduce && (
                      <motion.span key={`${now.run}-${i}`} aria-hidden="true" className="absolute -bottom-px left-0 block h-px w-full bg-ink"
                        style={{ originX: 0 }} initial={{ scaleX: 0 }} animate={{ scaleX: 1 }}
                        transition={{ duration: LEARNING_BEAT_MS[i] / 1000, ease: "linear" }} />
                    )}
                  </li>
                );
              })}
            </ol>
          </div>
        </div>

        <div className="lp-reveal mt-14 border-t border-[rgb(222,226,230)] pt-8 md:mt-20">
          <div className="grid grid-cols-3 gap-6">
            {s.stats.map((st) => (
              <p key={st.l}>
                <span className="block text-[36px] font-medium leading-none tracking-[-0.04em] text-ink md:text-[56px]">{st.n}</span>
                <span className="mt-2 block text-[14px] leading-snug text-body md:text-[15px]">{st.l}</span>
              </p>
            ))}
          </div>
          <p className="mt-6 text-[12px] text-[rgb(99,109,122)]">{s.note}</p>
        </div>
      </Container>
    </section>
  );
}
