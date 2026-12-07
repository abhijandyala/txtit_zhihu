// Scene: the call. Txtit and the buyer joined by a live waveform; captions with translation; a lesson is used;
// the call ends with an outcome and a follow-up email draft that waits for the owner's approval.
import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence, useInView } from "motion/react";
import { BookMarked, Clock, Mail, Paperclip, ShieldCheck } from "lucide-react";
import { C, CARD, Stage, T, useTimeline } from "./scene";
import { useStrings } from "./shared";
import { Mark } from "./shared";

// Beats (ms each). step: 0 calling · 1 live + disclosure · 2 buyer reply · 3 agent offer · 4 lesson tag ·
// 5 call ended + outcome · 6 email draft slides in · 7 final (hold)
const STEPS = [700, 2000, 1700, 900, 1300, 1000, 600];
const FINAL_TIME = 108; // 01:48 on the clock when the call ends
const LIVE_MS = STEPS[1] + STEPS[2] + STEPS[3] + STEPS[4];

const STR = {
  en: {
    label: "Txtit calls Sato at Ishigaki Denzai: it discloses it is an AI, offers the catalogue, test reports and PSE status using a learned lesson, and drafts a follow-up email that waits for approval.",
    txtit: "Txtit", agent: "AI agent", sato: "Sato", company: "Ishigaki Denzai",
    calling: "Calling", live: "Live", ended: "Call ended",
    disclosure: "AI disclosure", lessonUsed: "Lesson used",
    tr1: "I'm Txtit, an AI assistant. This call is transcribed.",
    tr2: "Sure. Could you send the details by email?",
    tr3: "I'll email the catalogue, test reports and PSE status.",
    outcome: "Info by email",
    emailH: "Follow-up email", draft: "Draft", to: "To",
    files: ["Catalogue.pdf", "Test reports.pdf", "PSE status.pdf"],
    waiting: "Waiting for your approval",
  },
  zh: {
    label: "Txtit 给石垣电材的佐藤打电话：先说明自己是 AI，用上一条经验提出发送目录、检测报告和 PSE 状态，最后起草一封等你批准的跟进邮件。",
    agent: "AI 助手", sato: "佐藤", company: "石垣电材",
    calling: "呼叫中", live: "通话中", ended: "通话结束",
    disclosure: "AI 身份告知", lessonUsed: "用上了经验",
    tr1: "我是 AI 助手 Txtit，本次通话会被转写。",
    tr2: "好的，资料能发邮件给我们吗？",
    tr3: "我会把目录、检测报告和 PSE 状态通过邮件发给您。",
    outcome: "邮件发送资料",
    emailH: "跟进邮件", draft: "草稿", to: "收件人",
    files: ["产品目录.pdf", "检测报告.pdf", "PSE 状态.pdf"],
    waiting: "等待你批准",
  },
};

const JA = [
  "AIアシスタントのTxtitと申します。この通話は文字起こしされます。",
  "はい。資料をメールでいただけますか。",
  "カタログと試験報告書、PSEマークの状況をメールでお送りします。",
];
const SUBJECT = "カタログ・試験報告書・PSE状況";

const fmt = (sec) => {
  const s = Math.max(0, Math.round(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
};

// ---------- waveform: one rAF loop writes bar heights directly (no React re-render per frame) ----------
const BARS = 46;
const WAVE_W = 520;
const WAVE_H = 96;
const PITCH = WAVE_W / BARS;
const BAR_W = 4;

function Waveform({ live, speaker, reduce }) {
  const svg = useRef(null);
  const bars = useRef([]);
  const inView = useInView(svg, { amount: 0.1 });
  const target = useRef({ amp: 0, center: 0.25 });
  target.current = { amp: live ? 1 : 0, center: speaker === "buyer" ? 0.76 : 0.24 };

  useEffect(() => {
    if (reduce || !inView) return undefined;
    let raf;
    let amp = 0;
    let center = target.current.center;
    let last = 0;
    const tick = (now) => {
      const dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016;
      last = now;
      const tg = target.current;
      amp += (tg.amp - amp) * Math.min(1, dt * 3.2);
      center += (tg.center - center) * Math.min(1, dt * 2.4);
      const t = now / 1000;
      for (let i = 0; i < BARS; i += 1) {
        const el = bars.current[i];
        if (el) {
          const u = i / (BARS - 1);
          const taper = Math.pow(Math.sin(Math.PI * u), 0.7);
          const env = 0.28 + 0.72 * Math.exp(-((u - center) ** 2) / (2 * 0.2 * 0.2));
          const n = 0.55 * Math.abs(Math.sin(t * 2.3 + i * 0.52)) + 0.45 * Math.abs(Math.sin(t * 3.9 + i * 1.27 + 0.8));
          const h = 3 + amp * taper * env * n * (WAVE_H - 8);
          el.setAttribute("height", h.toFixed(2));
          el.setAttribute("y", ((WAVE_H - h) / 2).toFixed(2));
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [reduce, inView]);

  return (
    <svg ref={svg} width={WAVE_W} height={WAVE_H} viewBox={`0 0 ${WAVE_W} ${WAVE_H}`} style={{ display: "block", overflow: "visible" }}>
      {Array.from({ length: BARS }, (_, i) => (
        <rect key={i} ref={(el) => { bars.current[i] = el; }} x={i * PITCH + (PITCH - BAR_W) / 2} y={(WAVE_H - 3) / 2}
          width={BAR_W} height={3} rx={BAR_W / 2} fill={C.ink} opacity={0.82} />
      ))}
    </svg>
  );
}

// ---------- call clock: counts up while live, freezes at 01:48 ----------
function CallClock({ live, ended }) {
  const [sec, setSec] = useState(0);
  useEffect(() => {
    if (!live) return undefined;
    const start = Date.now();
    const rate = FINAL_TIME / (LIVE_MS / 1000);
    const id = window.setInterval(() => setSec(Math.min(FINAL_TIME - 1, ((Date.now() - start) / 1000) * rate)), 120);
    return () => window.clearInterval(id);
  }, [live]);
  return <span style={{ fontVariantNumeric: "tabular-nums" }}>{fmt(ended ? FINAL_TIME : sec)}</span>;
}

// ---------- small pieces ----------
const Pill = ({ children, style }) => (
  <span style={{ display: "inline-flex", alignItems: "center", gap: 6, height: 26, padding: "0 10px", borderRadius: 999,
    fontSize: 12.5, fontWeight: 500, letterSpacing: "-0.005em", whiteSpace: "nowrap", ...style }}>{children}</span>
);

const ICON = { strokeWidth: 1.5, width: 14, height: 14 };

function Caption({ who, ja, tr, on, dim, reduce, delay = 0, tag }) {
  return (
    <motion.div initial={reduce ? false : { opacity: 0, y: 12 }}
      animate={on ? { opacity: dim ? 0.42 : 1, y: 0 } : { opacity: 0, y: 12 }}
      transition={T(0.7, on && !dim ? delay : 0)} style={{ marginBottom: 18 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, height: 26, marginBottom: 6 }}>
        <span style={{ fontSize: 13, fontWeight: 500, color: C.mute }}>{who}</span>
        {tag}
      </div>
      <p style={{ margin: 0, fontSize: 16, lineHeight: 1.5, color: C.ink, letterSpacing: "0.01em" }}>{ja}</p>
      <p style={{ margin: "3px 0 0", fontSize: 14, lineHeight: 1.45, color: C.body }}>{tr}</p>
    </motion.div>
  );
}

export default function SceneCall({ active = true }) {
  const s = useStrings(STR);
  const { ref, step, run, reduce } = useTimeline(STEPS, { active });
  const at = (n) => step >= n;
  const live = at(1) && !at(5);
  const ended = at(5);
  const speaker = at(2) && !at(3) ? "buyer" : "agent";
  const init = (v) => (reduce ? false : v);

  return (
    <Stage label={s.label}>
      <div ref={ref} style={{ position: "absolute", inset: 0 }}>
      <div key={run} style={{ position: "absolute", inset: 0 }}>
        {/* status: calling -> live + clock -> call ended */}
        <div style={{ position: "absolute", left: 0, right: 0, top: 34, display: "flex", justifyContent: "center" }}>
          <motion.div initial={init({ opacity: 0, y: -6 })} animate={{ opacity: 1, y: 0 }} transition={T(0.6, 0.1)}
            style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 13, color: C.body, fontWeight: 500 }}>
            <span style={{ position: "relative", width: 8, height: 8 }}>
              <motion.span animate={{ backgroundColor: live ? C.seal : C.faint }} transition={T(0.4)}
                style={{ position: "absolute", inset: 0, borderRadius: 999 }} />
              {live && !reduce && (
                <motion.span initial={{ scale: 1, opacity: 0.45 }} animate={{ scale: 2.6, opacity: 0 }}
                  transition={{ duration: 1.6, repeat: Infinity, ease: "easeOut" }}
                  style={{ position: "absolute", inset: 0, borderRadius: 999, background: C.seal }} />
              )}
            </span>
            <AnimatePresence mode="wait" initial={false}>
              <motion.span key={ended ? "e" : live ? "l" : "c"} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }} transition={T(0.3)} style={{ color: live ? C.ink : C.body }}>
                {ended ? s.ended : live ? s.live : s.calling}
              </motion.span>
            </AnimatePresence>
            <span style={{ color: C.faint }}>·</span>
            <span style={{ color: C.mute }}><CallClock live={live} ended={ended} /></span>
          </motion.div>
        </div>

        {/* Txtit */}
        <motion.div initial={init({ opacity: 0, x: -12 })} animate={{ opacity: 1, x: 0 }} transition={T(0.7, 0.05)}
          style={{ position: "absolute", left: 70, top: 76, width: 92, textAlign: "center" }}>
          <div style={{ width: 60, height: 60, margin: "0 auto", borderRadius: 16, background: C.ink, display: "flex",
            alignItems: "center", justifyContent: "center" }}>
            <Mark size={28} color={C.white} />
          </div>
          <div style={{ marginTop: 12, fontSize: 15, fontWeight: 600, color: C.ink, letterSpacing: "-0.01em" }}>{s.txtit}</div>
          <div style={{ marginTop: 2, fontSize: 13, color: C.mute }}>{s.agent}</div>
        </motion.div>

        {/* Sato */}
        <motion.div initial={init({ opacity: 0, x: 12 })} animate={{ opacity: 1, x: 0 }} transition={T(0.7, 0.12)}
          style={{ position: "absolute", left: 718, top: 76, width: 132, textAlign: "center" }}>
          <div style={{ width: 60, height: 60, margin: "0 auto", borderRadius: 999, background: C.white, border: `1px solid ${C.line}`,
            display: "flex", alignItems: "center", justifyContent: "center", fontSize: 22, color: C.ink, fontWeight: 500 }}>佐</div>
          <div style={{ marginTop: 12, fontSize: 15, fontWeight: 600, color: C.ink, letterSpacing: "-0.01em" }}>{s.sato}</div>
          <div style={{ marginTop: 2, fontSize: 13, color: C.mute }}>{s.company}</div>
        </motion.div>

        {/* the line between them: a quiet dotted track while calling, then the live waveform */}
        <div style={{ position: "absolute", left: 190, top: 58, width: WAVE_W, height: WAVE_H }}>
          <motion.svg width={WAVE_W} height={WAVE_H} style={{ position: "absolute", inset: 0 }}
            initial={false} animate={{ opacity: at(1) ? 0 : 1 }} transition={T(0.5)}>
            <motion.line x1={8} x2={WAVE_W - 8} y1={WAVE_H / 2} y2={WAVE_H / 2} stroke={C.faint} strokeWidth={1.5}
              strokeDasharray="2 7" strokeLinecap="round"
              initial={init({ pathLength: 0 })} animate={{ pathLength: 1 }} transition={T(1.0, 0.2)} />
          </motion.svg>
          <motion.div initial={false} animate={{ opacity: at(1) ? 1 : 0 }} transition={T(0.5)} style={{ position: "absolute", inset: 0 }}>
            <Waveform live={live} speaker={speaker} reduce={reduce} />
          </motion.div>
        </div>

        {/* outcome */}
        <div style={{ position: "absolute", left: 0, right: 0, top: 168, display: "flex", justifyContent: "center" }}>
          <motion.div initial={init({ opacity: 0, y: 8, scale: 0.96 })}
            animate={ended ? { opacity: 1, y: 0, scale: 1 } : { opacity: 0, y: 8, scale: 0.96 }} transition={T(0.6, 0.25)}>
            <Pill style={{ ...CARD, borderRadius: 999, height: 32, padding: "0 14px", fontSize: 13.5, color: C.ink }}>
              <Mail {...ICON} color={C.ink} /> {s.outcome}
            </Pill>
          </motion.div>
        </div>

        {/* captions: centred while the call runs, slide left when the email draft arrives */}
        <motion.div initial={false} animate={{ x: at(6) ? -150 : 0 }} transition={T(0.9)}
          style={{ position: "absolute", left: 190, top: 226, width: 520 }}>
          <Caption who={s.txtit} ja={JA[0]} tr={s.tr1} on={at(1)} dim={at(2)} reduce={reduce} delay={0.35}
            tag={<Pill style={{ border: `1px solid ${C.line}`, background: C.white, color: C.mute, height: 24, fontSize: 12 }}>
              <ShieldCheck {...ICON} width={13} height={13} /> {s.disclosure}</Pill>} />
          <Caption who={s.sato} ja={JA[1]} tr={s.tr2} on={at(2)} dim={at(3)} reduce={reduce} delay={0.15} />
          <Caption who={s.txtit} ja={JA[2]} tr={s.tr3} on={at(3)} dim={false} reduce={reduce} delay={0.15}
            tag={
              <motion.span initial={init({ opacity: 0, scale: 0.9, x: -4 })}
                animate={at(4) ? { opacity: 1, scale: 1, x: 0 } : { opacity: 0, scale: 0.9, x: -4 }}
                transition={{ type: "spring", stiffness: 420, damping: 30 }} style={{ display: "inline-flex" }}>
                <Pill style={{ background: C.sealSoft, color: C.seal, height: 24, fontSize: 12 }}>
                  <BookMarked {...ICON} width={13} height={13} /> {s.lessonUsed}
                </Pill>
              </motion.span>
            } />
        </motion.div>

        {/* follow-up email draft */}
        <motion.div initial={init({ opacity: 0, x: 28 })} animate={at(6) ? { opacity: 1, x: 0 } : { opacity: 0, x: 28 }}
          transition={T(0.9, 0.12)} style={{ ...CARD, position: "absolute", left: 588, top: 222, width: 272, padding: 18 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: 13, color: C.mute, fontWeight: 500 }}>
              <Mail {...ICON} /> {s.emailH}
            </span>
            <Pill style={{ background: C.fog, color: C.body, height: 22, fontSize: 11.5, padding: "0 8px" }}>{s.draft}</Pill>
          </div>
          <div style={{ marginTop: 14, fontSize: 13, color: C.mute }}>
            {s.to} <span style={{ color: C.ink }}>{s.sato} · {s.company}</span>
          </div>
          <div style={{ marginTop: 6, fontSize: 15, lineHeight: 1.45, fontWeight: 600, color: C.ink }}>{SUBJECT}</div>
          <div style={{ height: 1, background: C.line, margin: "14px 0 10px" }} />
          {s.files.map((f, i) => (
            <motion.div key={f} initial={init({ opacity: 0, y: 6 })} animate={at(6) ? { opacity: 1, y: 0 } : { opacity: 0, y: 6 }}
              transition={T(0.5, 0.45 + i * 0.08)}
              style={{ display: "flex", alignItems: "center", gap: 8, height: 28, fontSize: 13.5, color: C.body }}>
              <Paperclip {...ICON} color={C.mute} /> {f}
            </motion.div>
          ))}
          <motion.div initial={init({ opacity: 0 })} animate={at(6) ? { opacity: 1 } : { opacity: 0 }} transition={T(0.5, 0.75)}
            style={{ marginTop: 12 }}>
            <Pill style={{ background: C.mist, border: `1px solid ${C.line}`, color: C.ink, height: 30, fontSize: 13 }}>
              <Clock {...ICON} /> {s.waiting}
            </Pill>
          </motion.div>
        </motion.div>
      </div>
      </div>
    </Stage>
  );
}
