// "Everything it does" bento + "Real calls" split. Layout copied from Booked's bento / split sections.
import { useEffect, useRef, useState } from "react";
import { BadgeDollarSign, Ban, MessagesSquare, Check, Clock, LoaderCircle, Stamp, UserCheck } from "lucide-react";
import { useReveal, useStrings } from "./shared";

const LINE = "border-[rgb(222,226,230)]";
const reduced = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// true once `ref` has scrolled into view
const useInView = (threshold = 0.3) => {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || seen) return undefined;
    if (!("IntersectionObserver" in window)) { setSeen(true); return undefined; }
    const io = new IntersectionObserver(([e]) => e.isIntersecting && setSeen(true), { threshold });
    io.observe(el);
    return () => io.disconnect();
  }, [seen, threshold]);
  return [ref, seen];
};

// Counts 0 -> target once `go` is true (Booked's results row counts up the same way)
const useCountUp = (target, go, ms = 1600) => {
  const [v, setV] = useState(0);
  useEffect(() => {
    if (!go) return undefined;
    if (reduced()) { setV(target); return undefined; }
    let raf; const t0 = performance.now();
    const tick = (t) => {
      const p = Math.min(1, (t - t0) / ms);
      setV(Math.round(target * (1 - Math.pow(1 - p, 3))));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, go, ms]);
  return v;
};

const ExampleTag = ({ children, className = "" }) => (
  <span className={`rounded border ${LINE} bg-white px-1.5 py-0.5 lp-mono text-[10px] uppercase tracking-[0.08em] text-[rgb(99,109,122)] ${className}`}>{children}</span>
);

// ---------- iPhone mock (Booked: rounded-[48px] p-2 frame, 390x844 screen scaled to fit) ----------
const Phone = ({ width, label, children }) => {
  const scale = (width - 16) / 390;
  return (
    <div role="img" aria-label={label} className="relative shrink-0 rounded-[48px] bg-[rgb(39,41,45)] p-2 shadow-[inset_0_0_0_1px_rgba(255,255,255,0.14)]" style={{ width }}>
      <div aria-hidden="true" className="pointer-events-none relative select-none overflow-hidden rounded-[40px] bg-[rgb(248,248,248)]" style={{ height: 844 * scale }}>
        <div className="absolute left-1/2 top-[11px] z-10 h-[30px] w-[100px] -translate-x-1/2 rounded-full bg-night" />
        <div className="absolute left-0 top-0 origin-top-left" style={{ width: 390, height: 844, transform: `scale(${scale})` }}>
          <div className="flex justify-between px-8 pt-4 text-[15px] font-semibold text-ink"><span>9:41</span><span>5G</span></div>
          <div className="space-y-4 px-4 pt-16">{children}</div>
        </div>
      </div>
    </div>
  );
};

const CallingCard = ({ title, sub }) => (
  <section className="flex items-center gap-4 rounded-panel border border-ink bg-white p-6">
    <LoaderCircle className="h-6 w-6 shrink-0 animate-spin text-ink" aria-hidden="true" />
    <div className="min-w-0">
      <p className="text-2xl font-medium tracking-[-0.02em] text-ink">{title}</p>
      <p className="mt-1 text-sm text-body">{sub}</p>
    </div>
  </section>
);

const LatestCard = ({ eyebrow, name, outcome, dark, summary, foot }) => (
  <section className="rounded-panel border border-hairline bg-white p-6">
    <p className="lp-mono text-xs font-medium uppercase leading-4 tracking-[0.08em] text-[rgb(168,168,174)]">{eyebrow}</p>
    <div className="mt-2 flex flex-wrap items-baseline justify-between gap-3">
      <h4 className="text-2xl font-medium tracking-[-0.02em] text-ink">{name}</h4>
      <span className={`rounded-lg px-3 py-1 text-[15px] ${dark ? "bg-ink text-white" : "bg-fill text-ink"}`}>{outcome}</span>
    </div>
    <p className="mt-3 break-words text-lg text-body">{summary}</p>
    {foot}
  </section>
);

// ---------- "Lessons over time" chart (Booked's recharts look, drawn by hand: 926x256 svg) ----------
const CH = { w: 926, h: 256, l: 44, r: 910, t: 16, b: 226, max: 24 };
const POINTS = [
  { k: "P1", v: 5, real: false }, { k: "P2", v: 10, real: false, applied: true }, { k: "P3", v: 14, real: false },
  { k: "R1", v: 17, real: true, applied: true }, { k: "R2", v: 19, real: true, applied: true }, { k: "R3", v: 22, real: true, applied: true },
];
const px = (i) => CH.l + (i * (CH.r - CH.l)) / (POINTS.length - 1);
const py = (v) => CH.b - (v / CH.max) * (CH.b - CH.t);

// monotone cubic path (same curve type recharts uses for type="monotone")
const monotonePath = (pts) => {
  const n = pts.length;
  const d = pts.slice(1).map((p, i) => (p.y - pts[i].y) / (p.x - pts[i].x));
  const m = pts.map((_, i) => (i === 0 ? d[0] : i === n - 1 ? d[n - 2] : d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2));
  let s = `M${pts[0].x},${pts[0].y}`;
  for (let i = 0; i < n - 1; i += 1) {
    const h = (pts[i + 1].x - pts[i].x) / 3;
    s += `C${pts[i].x + h},${pts[i].y + m[i] * h},${pts[i + 1].x - h},${pts[i + 1].y - m[i + 1] * h},${pts[i + 1].x},${pts[i + 1].y}`;
  }
  return s;
};

const LessonsChart = ({ s }) => {
  const pts = POINTS.map((p, i) => ({ x: px(i), y: py(p.v) }));
  return (
    <svg width="100%" height="100%" viewBox={`0 0 ${CH.w} ${CH.h}`} className="block">
      {[0, 6, 12, 18, 24].map((t) => (
        <g key={t}>
          <line x1={CH.l} x2={CH.r} y1={py(t)} y2={py(t)} stroke="#E6E8EB" />
          <text x="36" y={py(t)} dy="0.355em" textAnchor="end" fontSize="12" fill="#666">{t}</text>
        </g>
      ))}
      {POINTS.map((p, i) => p.applied && (
        <g key={p.k}>
          <line x1={px(i)} x2={px(i)} y1={CH.b} y2={CH.t} stroke="#27292D" strokeDasharray="4 4" />
          <text x={px(i)} y="11" textAnchor="middle" fontSize="11" fill="#505761">{s.applied}</text>
        </g>
      ))}
      <path d={monotonePath(pts)} stroke="#27292D" strokeWidth="1.5" fill="none" />
      {POINTS.map((p, i) => (
        <circle key={p.k} cx={px(i)} cy={py(p.v)} r="5" stroke="#fff" strokeWidth="2"
          fill={p.real ? "#27292D" : "#A8A8AE"} />
      ))}
      {POINTS.map((p, i) => (
        <text key={p.k} x={px(i)} y="234" dy="0.71em" textAnchor="middle" fontSize="11" fontFamily="'Geist Mono Variable', ui-monospace, monospace" fill="#666">{p.k}</text>
      ))}
    </svg>
  );
};

// The mini "Playbook" screen: a 1040px-wide app view scaled to the card, like Booked's app-window
const APP_W = 1040;
const APP_H = 540;
const MiniApp = ({ s }) => {
  const ref = useRef(null);
  const [scale, setScale] = useState(0.707);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const fit = () => el.clientWidth && setScale(el.clientWidth / APP_W);
    fit();
    if (!("ResizeObserver" in window)) return undefined;
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const stats = [[s.mLessons, 22], [s.mConvos, 7], [s.mCountries, 3], [s.mApplied, 9]];
  return (
    <div ref={ref} role="img" aria-label={s.chartAlt} className={`relative overflow-hidden rounded-xl border ${LINE} bg-white`}>
      <div aria-hidden="true" className="pointer-events-none relative select-none overflow-hidden"
        style={{ height: APP_H * scale, WebkitMaskImage: "linear-gradient(rgb(0,0,0) 82%, transparent)", maskImage: "linear-gradient(rgb(0,0,0) 82%, transparent)" }}>
        <div className="absolute left-0 top-0 origin-top-left bg-white px-8 pt-6 text-left" style={{ width: APP_W, transform: `scale(${scale})` }}>
          <div className="flex items-end justify-between gap-6">
            <div>
              <p className="text-[28px] font-medium leading-tight tracking-[-0.02em] text-ink">{s.appTitle}</p>
              <p className="mt-1 text-[17px] text-body">Shenzhen Brightway Lighting</p>
            </div>
            <ExampleTag className="text-[12px]">{s.example}</ExampleTag>
          </div>
          <div className="mt-6 grid grid-cols-4 gap-px overflow-hidden rounded-panel border border-hairline bg-hairline">
            {stats.map(([k, v]) => (
              <div key={k} className="bg-white p-5">
                <p className="text-sm text-body">{k}</p>
                <p className="mt-1 text-[32px] font-normal leading-tight tracking-[-0.03em] text-ink">{v}</p>
              </div>
            ))}
          </div>
          <section className="mt-6 rounded-panel border border-hairline bg-white p-6">
            <h5 className="mb-4 text-lg font-medium tracking-[-0.01em] text-ink">{s.chartTitle}</h5>
            <div className="mt-4 h-64 w-full"><LessonsChart s={s} /></div>
            <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-body">
              <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[rgb(168,168,174)]" />{s.lPractice}</span>
              <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-ink" />{s.lReal}</span>
              <span className="flex items-center gap-1.5"><span className="h-3 border-l border-dashed border-ink" />{s.applied}</span>
              <span className="lp-mono text-[11px] text-[rgb(168,168,174)]">{s.lLetters}</span>
            </div>
          </section>
        </div>
      </div>
      <ul className="sr-only">{POINTS.map((p) => <li key={p.k}>{`${p.k}: ${p.v} ${s.mLessons}`}</li>)}</ul>
    </div>
  );
};

// ---------- Bento card shell (Booked: rounded-xl, p-6 pb-0 header, mt-6 body) ----------
const Card = ({ title, sub, className, dark = false, bodyClass = "px-6 pb-6", children }) => (
  <div className={`lp-reveal flex flex-col overflow-hidden rounded-xl ${className}`}>
    <div className="p-6 pb-0">
      <h3 className={`text-balance text-[20px] font-medium tracking-[-0.02em] ${dark ? "text-white" : "text-[rgb(39,41,45)]"}`}>{title}</h3>
      {sub && <p className={`mt-1.5 text-[14px] leading-relaxed ${dark ? "text-white/70" : "text-[rgb(80,87,97)]"}`}>{sub}</p>}
    </div>
    <div className={`mt-6 min-h-0 flex-1 ${bodyClass}`}>{children}</div>
  </div>
);

const ResultsRow = ({ s }) => {
  const [ref, seen] = useInView(0.4);
  const items = [[s.rReplies, 2], [s.rMeetings, 1], [s.rCalls, 3], [s.rLessons, 21]];
  return (
    <div ref={ref} role="img" aria-label={items.map(([k, v]) => `${k} ${v}`).join(", ")}>
      <div aria-hidden="true" className="pointer-events-none select-none">
        <div className="grid grid-cols-2 gap-px overflow-hidden rounded-panel border border-hairline bg-hairline md:grid-cols-4">
          {items.map(([k, v]) => <Stat key={k} label={k} target={v} go={seen} />)}
        </div>
      </div>
    </div>
  );
};
const Stat = ({ label, target, go }) => {
  const v = useCountUp(target, go);
  return (
    <div className="bg-white p-4 sm:p-5">
      <p className="text-sm text-body">{label}</p>
      <p className="mt-1 text-[28px] font-normal leading-tight tracking-[-0.03em] text-ink tabular-nums sm:text-[32px]">{v}</p>
    </div>
  );
};

const EN = {
  h2: "One salesperson, every market covered", example: "Example",
  learnT: "It learns over time", learnP: "From practice calls and real calls.",
  appTitle: "Playbook", mLessons: "Lessons", mConvos: "Conversations", mCountries: "Countries", mApplied: "Lessons applied",
  chartTitle: "Lessons over time", chartAlt: "Example Playbook: 22 lessons, 7 conversations, 3 countries, 9 lessons applied, rising across practice and real calls",
  applied: "Lesson applied", lPractice: "Practice call", lReal: "Real call", lLetters: "P practice call · R real call",
  langT: "Speaks their language", langP: "17 languages. It always says it's an AI.",
  langAlt: "A call to Sato in Japanese, and the latest call with Ishigaki Denzai",
  cCalling: "Calling Sato…", cCallingSub: "Japanese · AI disclosed · transcribed",
  lcEyebrow: "Latest call · Thu", lcName: "Ishigaki Denzai", lcOutcome: "Info by email",
  lcSummary: "Wants the catalogue, test reports and PSE status for an internal review.", lcFoot: "Transcript saved · 日本語 + English",
  lessonT: "Every call becomes a lesson", k1: "invented facts", k2: "lessons kept",
  resT: "Results you can see", resP: "Your Today briefing, updated live.",
  rReplies: "Replies waiting", rMeetings: "Meetings booked", rCalls: "Calls", rLessons: "New lessons",
  safeT: "Safe by design",
  safe: ["Always says it's an AI and the call is transcribed", "Only calls buyers who asked", "Their working hours, their time zone",
    "“Stop” means never again", "Never invents a price or a certificate", "Nothing is sent without your approval"],
  rcH2: "Gets better every call",
  rcBody: "Each call is checked against its transcript. New lessons go into the playbook, and the next call uses them.",
  rcAlt: "A call on the owner's phone: calling Sato, then the result, which used a lesson from another Japanese buyer",
  rcSub: "Ringing in Tokyo", rcEy: "Latest call · just now", rcName: "Sato",
  rcSummary: "Ishigaki Denzai · wants the catalogue, test reports and PSE status by email.",
  rcUsed: "Used a lesson learned from another Japanese buyer",
};
const ZH = {
  h2: "一个业务员，覆盖每个市场", example: "示例",
  learnT: "它会持续学习", learnP: "来自练习通话和真实通话。",
  appTitle: "经验手册", mLessons: "经验", mConvos: "对话", mCountries: "国家", mApplied: "已用上的经验",
  chartTitle: "经验随时间增长", chartAlt: "示例经验手册：22 条经验、7 次对话、3 个国家、9 条经验已用上，从练习通话到真实通话持续增长",
  applied: "用上经验", lPractice: "练习通话", lReal: "真实通话", lLetters: "P 练习通话 · R 真实通话",
  langT: "说对方的语言", langP: "支持 17 种语言，始终说明自己是 AI。",
  langAlt: "用日语呼叫佐藤，以及与石垣電材的最近一次通话",
  cCalling: "正在呼叫佐藤…", cCallingSub: "日语 · 已说明是 AI · 通话转写",
  lcEyebrow: "最近通话 · 周四", lcName: "石垣電材", lcOutcome: "邮件发资料",
  lcSummary: "想要产品目录、检测报告和 PSE 状态，用于内部审核。", lcFoot: "已保存转写 · 日语 + 中文",
  lessonT: "每通电话都变成经验", k1: "编造的事实", k2: "留存的经验",
  resT: "效果一目了然", resP: "「今日简报」实时更新。",
  rReplies: "待处理回复", rMeetings: "已安排会面", rCalls: "通话", rLessons: "新经验",
  safeT: "安全是设计出来的",
  safe: ["始终说明自己是 AI，通话会被转写", "只给主动要求通话的买家打电话", "按对方的工作时间和时区", "对方说“停止”，就永不再联系",
    "从不编造价格或认证", "未经你批准，什么都不会发出"],
  rcH2: "越打越会打",
  rcBody: "每通电话都对照转写复盘。新经验写进经验手册，下一通电话直接用上。",
  rcAlt: "老板手机上的一通电话：先呼叫佐藤，然后显示结果，用上了从另一位日本买家那里学到的经验",
  rcSub: "东京正在振铃", rcEy: "最近通话 · 刚刚", rcName: "佐藤",
  rcSummary: "石垣電材 · 希望通过邮件收到产品目录、检测报告和 PSE 状态。",
  rcUsed: "用上了从另一位日本买家那里学到的经验",
};
const SAFE_ICONS = [MessagesSquare, UserCheck, Clock, Ban, BadgeDollarSign, Stamp];

export function Everything() {
  const s = useStrings({ en: EN, zh: ZH });
  const root = useReveal();
  return (
    <section ref={root} className="bg-fog py-24 md:py-32">
      <div className="mx-auto w-full max-w-none px-5 sm:px-8 lg:px-12 2xl:px-16">
        <div className="lp-reveal">
          <h2 className="max-w-[640px] text-balance text-[32px] font-medium leading-[1.08] tracking-[-0.03em] text-[rgb(39,41,45)] md:text-[48px]">{s.h2}</h2>
        </div>

        <div className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12">
          <Card dark title={s.langT} sub={s.langP} className="bg-[rgb(39,41,45)] text-white lg:col-span-4 lg:row-span-2">
            <div className="flex justify-center">
              <Phone width={230} label={s.langAlt}>
                <p className="text-center text-[22px] font-medium tracking-[-0.02em] text-ink">Txtit · 日本語</p>
                <CallingCard title={s.cCalling} sub={s.cCallingSub} />
                <LatestCard eyebrow={s.lcEyebrow} name={s.lcName} outcome={s.lcOutcome} summary={s.lcSummary}
                  foot={<p className="mt-4 text-sm text-body">{s.lcFoot}</p>} />
              </Phone>
            </div>
          </Card>

          <Card title={s.lessonT} className="bg-[rgb(241,244,244)] md:col-span-2 lg:col-span-8">
            <div className="grid grid-cols-2 gap-6">
              {[[0, s.k1], [22, s.k2]].map(([n, l]) => (
                <div key={l}>
                  <p className="text-[56px] font-medium tabular-nums leading-none tracking-[-0.04em] text-[rgb(39,41,45)]">{n}</p>
                  <p className="mt-2 text-[14px] text-[rgb(80,87,97)]">{l}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card title={s.resT} sub={s.resP} bodyClass="" className={`border ${LINE} bg-white md:col-span-2 lg:col-span-8`}>
            <div className="relative px-6 pb-6 pt-8 md:pt-0">
              <ExampleTag className="pointer-events-none absolute right-6 top-0 z-10 md:-top-[3.25rem]">{s.example}</ExampleTag>
              <ResultsRow s={s} />
            </div>
          </Card>

          <Card title={s.safeT} className={`border ${LINE} bg-white md:col-span-2 lg:col-span-12`}>
            <ul className="grid grid-cols-1 gap-4 sm:grid-cols-3 lg:grid-cols-6">
              {s.safe.map((t, i) => {
                const Icon = SAFE_ICONS[i];
                return (
                  <li key={t} className={`flex flex-col gap-3 border-t ${LINE} pt-4 sm:border-l sm:border-t-0 sm:pl-4 sm:pt-0`}>
                    <Icon className="h-5 w-5 text-[rgb(39,41,45)]" strokeWidth={1.5} aria-hidden="true" />
                    <span className="text-[14px] leading-snug text-[rgb(39,41,45)]">{t}</span>
                  </li>
                );
              })}
            </ul>
          </Card>
        </div>
      </div>
    </section>
  );
}

// Phone loop: "Calling…" for 3.6 s, then the result slides in (calling card dims), hold 5 s, repeat. Starts in view.
const usePhoneLoop = (go) => {
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (!go) return undefined;
    if (reduced()) { setDone(true); return undefined; }
    let t;
    const run = (next) => { setDone(next); t = setTimeout(() => run(!next), next ? 5000 : 3600); };
    run(false);
    return () => clearTimeout(t);
  }, [go]);
  return done;
};

export function RealCalls() {
  const s = useStrings({ en: EN, zh: ZH });
  const root = useReveal();
  const [phoneRef, seen] = useInView(0.35);
  const done = usePhoneLoop(seen);
  return (
    <section ref={root} className="bg-[#E4E7EB] py-24 md:py-32">
      <div className="mx-auto grid w-full max-w-none grid-cols-1 items-center gap-14 px-5 sm:px-8 lg:px-12 2xl:px-16 lg:grid-cols-12">
        <div className="lp-reveal lg:col-span-6">
          <h2 className="text-balance text-[40px] font-medium leading-[1.02] tracking-[-0.04em] text-[rgb(39,41,45)] md:text-[64px]">{s.rcH2}</h2>
          <p className="mt-4 max-w-[420px] text-[17px] leading-relaxed text-[rgb(80,87,97)]">{s.rcBody}</p>
        </div>
        <div ref={phoneRef} className="flex flex-col items-center gap-3 lg:col-span-6 lg:items-end">
          <ExampleTag>{s.example}</ExampleTag>
          <Phone width={300} label={s.rcAlt}>
            <div className={`transition-opacity duration-500 ${done ? "opacity-50" : "opacity-100"}`}>
              <CallingCard title={s.cCalling} sub={s.rcSub} />
            </div>
            <div className={`transition-[opacity,transform] duration-500 ease-out ${done ? "translate-y-0 opacity-100" : "translate-y-2 opacity-0"}`}>
              <LatestCard dark eyebrow={s.rcEy} name={s.rcName} outcome={s.lcOutcome} summary={s.rcSummary}
                foot={(
                  <p className="mt-4 flex items-start gap-2 text-sm text-ink">
                    <span className="mt-px grid h-4 w-4 shrink-0 place-items-center rounded-full bg-seal text-white"><Check className="h-3 w-3" strokeWidth={3} /></span>
                    {s.rcUsed}
                  </p>
                )} />
            </div>
          </Phone>
        </div>
      </div>
    </section>
  );
}
