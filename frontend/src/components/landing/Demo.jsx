// The live product demo under the hero (Booked's "product-film"), rebuilt for Txtit.
//
// Booked renders its real app at a fixed 1280 px canvas, scales it to the container width and shows a 600 px tall
// slice of it inside a browser-like window (12px radius, rgb(222,226,230) border, 32px chrome bar with three dots).
// Scenes are stacked and cross-fade (opacity, 700 ms); the canvas pans with a 700 ms transform transition to follow
// new content. Below the window sit the scene dots (mt-5, 6px dots, the active one 24px wide).
//
// Exports
//   HeroDemo (default)  window + dots; cycles Find -> Email -> Call -> Learn every ~6.5 s, pauses on hover,
//                       the step bar and the dots jump to a scene. Renders no background (the hero supplies it).
//   AppWindow           { label, tag, children, width = 1280, height = 600 }  scaled browser window around a canvas
//   AppFrame            { step, children, onStep }  the 1280 px app: sidebar + Find/Email/Call/Learn step bar + main
//   FindPanel, EmailPanel, CallPanel, LearnPanel   { instant }  each animates on mount (remount with a key to replay).
//     Inside AppWindow they use the desktop layout at canvas size. On their own (How it works) they are fluid
//     (about 340-1000 px wide) and sit in a fixed 440 px tall stage that pans to follow the animation, so the
//     frame never changes height. `instant` shows the final state (default: prefers-reduced-motion).
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  BadgeCheck, BookOpen, CalendarClock, Check, Circle, CircleCheck, Compass, LayoutDashboard, LoaderCircle, LogOut,
  PhoneCall, Search, Settings2, Users,
} from "lucide-react";
import { Mark, useStrings } from "./shared";

const QUIET = "text-[rgb(168,168,174)]";
const SCENE_MS = 6500;

const prefersReduced = () => typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/* ------------------------------------------------------------------ strings */

const SP_SUBJECT = "Paneles LED de 2700 K para hostelería";
const SP_BODY = [
  "Buenos días:",
  "Somos Shenzhen Brightway Lighting, fabricante de paneles LED, downlights y campanas industriales. Nuestros paneles de 2700 K tienen 5 años de garantía y certificación CE y RoHS.",
  "¿Le enviamos el catálogo y los informes de ensayo?",
  "Un saludo, Li Wei",
];
const ZH_SUBJECT = "面向酒店的 2700K LED 面板";
const ZH_BODY = [
  "您好：",
  "我们是 Shenzhen Brightway Lighting，生产 LED 面板、筒灯和工矿灯。我们的 2700K 面板质保 5 年，并通过 CE 和 RoHS 认证。",
  "需要我们把产品目录和检测报告发给您吗？",
  "此致，Li Wei",
];
const SP_REPLY = "Nos interesa. ¿Podemos hablarlo por teléfono la semana que viene?";

const CALL_LINES = [
  { who: "agent", ja: "お忙しいところ失礼いたします。Shenzhen Brightway LightingのLi Weiに代わってお電話しております、AIアシスタントのTxtitと申します。この通話は文字起こしされます。",
    zh: "您好，我是代表 Shenzhen Brightway Lighting 的 Li Wei 致电的 AI 助手 Txtit，本次通话会被转写。",
    en: "Sorry to interrupt. I'm Txtit, an AI assistant calling for Li Wei of Shenzhen Brightway Lighting. This call is transcribed." },
  { who: "buyer", ja: "はい、石垣電材の佐藤でございます。少しなら大丈夫です。",
    zh: "是的，我是石垣电材的佐藤，有一点时间。",
    en: "Yes, this is Sato at Ishigaki Denzai. I have a few minutes." },
  { who: "agent", ja: "カタログと試験報告書、PSEマークの状況をメールでお送りします。",
    zh: "我会把目录、检测报告和 PSE 状态通过邮件发给您。",
    en: "I'll email you the catalogue, the test reports and our PSE marking status." },
];

const DICT = {
  en: {
    lang: "en",
    nav: ["Today", "Discover", "Contacts", "Calls", "Playbook"],
    settings: "Settings",
    signOut: "Sign out",
    business: "Shenzhen Brightway Lighting",
    steps: ["Find", "Email", "Call", "Learn"],
    windowLabel: "Txtit app: {t} screen",
    example: "Example",
    // Find
    findH1: "Find buyers",
    findSub: "Real companies, with reasons and public contacts.",
    query: "LED lighting wholesalers in Japan that supply business hotels",
    search: "Search",
    searching: "Searching…",
    matches: "12 matches",
    ranked: "Ranked by fit",
    more: "+ 9 more matches",
    writeEmails: "Write first emails",
    why: "Why: LED wholesaler · supplies business hotels · public contact",
    japan: "Japan",
    rows: [
      { name: "Ishigaki Denzai", native: "石垣電材株式会社", contact: "Sato (佐藤)", fit: 91 },
      { name: "Hokkaido Sasaki Shokai", native: "株式会社北海道佐々木商会", contact: "葛西 真一", fit: 85 },
      { name: "Nakamura Corporation", native: "", contact: "Public inquiry address", fit: 84 },
    ],
    zhihuTitle: "From exporters on Zhihu",
    zhihuBody: "Japanese buyers review internally before they reply. Send the catalogue, test reports and PSE status together.",
    // Email
    emailH1: "First email to Grupo Saltoki",
    emailSub: "Sent only after you approve.",
    approve: "Approve & send",
    sent: "Sent",
    esLabel: "Español · they read",
    zhLabel: "中文 · you read",
    to: "To",
    toVal: "Grupo Saltoki · public inquiry address",
    replyFrom: "Reply from Grupo Saltoki",
    wantsCall: "Wants a call",
    replyTr: "We're interested. Can we talk by phone next week?",
    proposed: "Proposed time",
    slot: "Tue 10:00 Madrid = 17:00 Shenzhen",
    bothDays: "Inside both working days",
    // Call
    callH1: "Calling Ishigaki Denzai",
    callSub: "Requested by Sato (佐藤) · Japanese",
    live: "Live",
    carrying: "Lessons for this call",
    lessons: ["Catalogue + test reports + PSE in one email", "Use the public inquiry address", "Brief seasonal greeting first", "Two slots in their local time"],
    transcript: "Live transcript",
    speed: ["1x", "2x", "Skip"],
    agentName: "Txtit · AI",
    buyerName: "Sato 佐藤",
    lessonApplied: "Lesson applied",
    checks: ["AI + transcript notice", "Good time to talk", "Catalogue + reports offered", "Next step agreed", "Notes for Li Wei"],
    madeUp: "Made-up facts",
    // Learn
    learnH1: "After the call",
    learnSub: "Sato wants the catalogue, test reports and PSE status by email.",
    review: "Review follow-up",
    appliedH: "Lessons used",
    appliedBadge: "2 of 8",
    checked: "Checked against the transcript.",
    appliedCards: [
      { lesson: "Catalogue, test reports and PSE status in one email", quote: "カタログと試験報告書、PSEマークの状況をメールでお送りします。", tr: "I'll email the catalogue, test reports and PSE status." },
      { lesson: "Two specific slots in the buyer's local time", quote: "木曜の10時か金曜の14時（日本時間）はいかがでしょうか。", tr: "Thursday 10:00 or Friday 14:00, Japan time?" },
    ],
    taughtH: "Added to the playbook",
    tagNew: "New",
    tagStronger: "Stronger",
    taught: [
      { tag: "new", text: "Open the first call with a brief seasonal greeting.", scope: "Country · Japan" },
      { tag: "stronger", text: "Offer Japanese lighting buyers the catalogue, test reports and PSE marking status in one email.", scope: "Country · Japan" },
    ],
    stats: ["Lessons", "Conversations", "Countries"],
    countries: "Japan · Spain · UAE",
  },
  zh: {
    lang: "zh",
    nav: ["今日", "发现", "联系人", "通话", "经验库"],
    settings: "设置",
    signOut: "退出登录",
    steps: ["找客户", "发邮件", "打电话", "学经验"],
    windowLabel: "Txtit 应用：{t}界面",
    example: "示例",
    findH1: "寻找海外买家",
    findSub: "真实存在的公司，附理由和公开联系方式。",
    query: "为商务酒店供货的日本 LED 照明批发商",
    search: "搜索",
    searching: "搜索中…",
    matches: "12 家匹配",
    ranked: "按匹配度排序",
    more: "还有 9 家匹配",
    writeEmails: "写第一封邮件",
    why: "理由：LED 批发商 · 为商务酒店供货 · 有公开联系方式",
    japan: "日本",
    rows: [
      { name: "Ishigaki Denzai", native: "石垣電材株式会社", contact: "佐藤 (Sato)", fit: 91 },
      { name: "Hokkaido Sasaki Shokai", native: "株式会社北海道佐々木商会", contact: "葛西 真一", fit: 85 },
      { name: "Nakamura Corporation", native: "", contact: "公开咨询邮箱", fit: 84 },
    ],
    zhihuTitle: "来自知乎上的出口商",
    zhihuBody: "日本买家回复前会先内部审核。目录、检测报告和 PSE 状态最好一起发。",
    emailH1: "写给 Grupo Saltoki 的第一封邮件",
    emailSub: "你批准后才会发送。",
    approve: "批准并发送",
    sent: "已发送",
    esLabel: "Español · 对方看",
    zhLabel: "中文 · 你看",
    to: "收件人",
    toVal: "Grupo Saltoki · 公开咨询邮箱",
    replyFrom: "Grupo Saltoki 回复了",
    wantsCall: "想通电话",
    replyTr: "我们有兴趣。下周可以电话聊聊吗？",
    proposed: "建议时间",
    slot: "周二 10:00 马德里 = 17:00 深圳",
    bothDays: "在双方的工作时间内",
    callH1: "正在致电石垣电材",
    callSub: "佐藤先生预约 · 日语",
    live: "通话中",
    carrying: "本次通话的经验",
    lessons: ["目录、检测报告和 PSE 状态一起发", "用公开咨询邮箱", "先简短问候时节", "按对方当地时间给两个时段"],
    transcript: "实时转写",
    speed: ["1x", "2x", "跳过"],
    agentName: "Txtit · AI",
    buyerName: "佐藤 Sato",
    lessonApplied: "用上了经验",
    checks: ["说明 AI 身份和转写", "确认对方方便", "提供目录和报告", "约定下一步", "给 Li Wei 的笔记"],
    madeUp: "编造信息",
    learnH1: "通话之后",
    learnSub: "佐藤先生希望通过邮件收到目录、检测报告和 PSE 状态。",
    review: "查看跟进邮件",
    appliedH: "用上的经验",
    appliedBadge: "8 条用了 2 条",
    checked: "已对照通话转写核实。",
    appliedCards: [
      { lesson: "目录、检测报告和 PSE 状态放在一封邮件里", quote: "カタログと試験報告書、PSEマークの状況をメールでお送りします。", tr: "我会把目录、检测报告和 PSE 状态通过邮件发给您。" },
      { lesson: "按对方当地时间给出两个具体时段", quote: "木曜の10時か金曜の14時（日本時間）はいかがでしょうか。", tr: "周四 10 点或周五 14 点（日本时间）可以吗？" },
    ],
    taughtH: "写进经验库",
    tagNew: "新增",
    tagStronger: "加强",
    taught: [
      { tag: "new", text: "首次通话先简短问候时节，再谈正事。", scope: "国家 · 日本" },
      { tag: "stronger", text: "面向日本照明买家，把产品目录、检测报告和 PSE 标志状态放在同一封邮件里，方便对方先内部审核。", scope: "国家 · 日本" },
    ],
    stats: ["经验", "对话", "国家"],
    countries: "日本 · 西班牙 · 阿联酋",
  },
};

const useDemo = () => useStrings(DICT);

/* ------------------------------------------------------------------ timing + camera */

// Number of timeline marks passed since mount: 0..times.length
const useSteps = (times, instant) => {
  const [n, setN] = useState(instant ? times.length : 0);
  useEffect(() => {
    if (instant) {
      setN(times.length);
      return undefined;
    }
    setN(0);
    const ids = times.map((t, i) => setTimeout(() => setN(i + 1), t));
    return () => ids.forEach(clearTimeout);
  }, [times, instant]);
  return n;
};

const useTyping = (text, startMs, perChar, instant) => {
  const [k, setK] = useState(instant ? text.length : 0);
  useEffect(() => {
    if (instant) {
      setK(text.length);
      return undefined;
    }
    setK(0);
    let id;
    const t = setTimeout(() => {
      id = setInterval(() => setK((v) => (v >= text.length ? v : v + 1)), perChar);
    }, startMs);
    return () => {
      clearTimeout(t);
      clearInterval(id);
    };
  }, [text, startMs, perChar, instant]);
  return [text.slice(0, k), k >= text.length];
};

const useClock = (startSec, instant) => {
  const [s, setS] = useState(startSec);
  useEffect(() => {
    if (instant) return undefined;
    const id = setInterval(() => setS((v) => v + 1), 1000);
    return () => clearInterval(id);
  }, [instant]);
  const p = (x) => String(x).padStart(2, "0");
  return `${p(Math.floor(s / 60))}:${p(s % 60)}`;
};

// Camera: the window (or the standalone stage) pans so the newest content is in view.
const CamCtx = createContext(null);

const panTarget = (el, inner, viewH) => {
  if (!el || !inner) return 0;
  let top = 0;
  let node = el;
  while (node && node !== inner) {
    top += node.offsetTop;
    node = node.offsetParent;
  }
  if (node !== inner) return 0;
  const max = Math.max(0, Math.max(inner.offsetHeight, inner.scrollHeight) - viewH);
  return Math.min(max, Math.max(0, top + el.offsetHeight + 28 - viewH));
};

// Panels call this with the ref map and the key of the element to keep in view at this point of the timeline
const useFocus = (refs, key, n, instant) => {
  const cam = useContext(CamCtx);
  useEffect(() => {
    cam?.focus(key ? refs.current[key] : null, !instant && n > 0);
  }, [cam, refs, key, n, instant]);
};

// Standalone stage for How it works: fixed height, padded, pans inside
const Stage = ({ children }) => {
  const outer = useRef(null);
  const inner = useRef(null);
  const [cam, setCam] = useState({ y: 0, anim: false });
  const focus = useCallback((el, anim) => {
    const y = panTarget(el, inner.current, outer.current?.clientHeight ?? 440);
    setCam((c) => ({ y: anim ? Math.max(c.y, y) : y, anim }));
  }, []);
  const ctx = useMemo(() => ({ wide: false, focus }), [focus]);
  return (
    <div ref={outer} className="relative h-[440px] overflow-hidden bg-white text-left">
      <div
        ref={inner}
        className={`relative space-y-4 p-4 sm:p-6 ${cam.anim ? "transition-transform duration-700 ease-out motion-reduce:transition-none" : ""}`}
        style={{ transform: `translateY(${-cam.y}px)` }}
      >
        <CamCtx.Provider value={ctx}>{children}</CamCtx.Provider>
      </div>
    </div>
  );
};

// Each panel export: desktop layout inside a window, its own stage otherwise
const panel = (Body) => {
  const Panel = ({ instant }) => {
    const ctx = useContext(CamCtx);
    const inst = instant ?? prefersReduced();
    if (ctx?.wide) return <div className="space-y-6"><Body instant={inst} /></div>;
    return <Stage><Body instant={inst} /></Stage>;
  };
  return Panel;
};

const useWide = () => !!useContext(CamCtx)?.wide;

/* ------------------------------------------------------------------ shared bits (Booked's in-app classes) */

// opacity + 6px rise, like Booked's message/row reveals; layout is reserved so nothing jumps
const rv = (on) => `transition-[opacity,transform,background-color] duration-500 ease-out motion-reduce:transition-none ${on ? "opacity-100 translate-y-0" : "opacity-0 translate-y-1.5"}`;

// Booked's page-hero: rounded-panel border border-hairline bg-white p-6 sm:p-8, H1 40px/500/-0.02em, sub 22px
const PageHero = ({ title, sub, aside, children }) => {
  const wide = useWide();
  return (
    <section className={`rounded-panel border border-hairline bg-white ${wide ? "p-8" : "p-4 sm:p-6"}`}>
      <div className={`flex flex-wrap items-end justify-between ${wide ? "gap-6" : "gap-x-6 gap-y-3"}`}>
        <div className="min-w-0">
          <h1 className={`break-words font-medium leading-tight tracking-[-0.02em] text-ink ${wide ? "text-[40px]" : "text-[22px] sm:text-[28px]"}`}>{title}</h1>
          <p className={`mt-2 max-w-2xl text-body ${wide ? "text-[22px]" : "text-[14px] sm:text-[16px]"}`}>{sub}</p>
        </div>
        {aside && <div className="flex shrink-0 items-start gap-3">{aside}</div>}
      </div>
      {children}
    </section>
  );
};

// Booked's .btn .btn-lg (h-14 px-7, 8px radius) / compact outside the canvas. Primary = the view's one action (vermilion);
// a button turns primary at the moment the film wants it pressed.
const Btn = ({ primary = false, children }) => {
  const wide = useWide();
  const size = wide ? "h-14 px-7 text-base" : "h-9 px-3.5 text-[13px] sm:h-10 sm:px-4 sm:text-sm";
  const look = primary ? "border border-seal bg-seal text-white" : "border border-hairline bg-white text-ink";
  return <span className={`inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[8px] font-medium transition-colors duration-300 ${size} ${look}`}>{children}</span>;
};

const SectionTitle = ({ children }) => {
  const wide = useWide();
  return <h2 className={`font-medium tracking-[-0.02em] text-ink ${wide ? "text-2xl" : "text-[17px] sm:text-xl"}`}>{children}</h2>;
};

const Card = ({ children, className = "" }) => {
  const wide = useWide();
  return <section className={`rounded-panel border border-hairline bg-white ${wide ? "p-8" : "p-4 sm:p-5"} ${className}`}>{children}</section>;
};

const MonoTag = ({ children, className = "" }) => (
  <span className={`lp-mono text-[11px] uppercase tracking-[0.08em] ${QUIET} ${className}`}>{children}</span>
);

/* ------------------------------------------------------------------ Find */

const FIND_T = [1900, 2500, 2800, 3100, 3600, 4300];
// 1 searching, 2 header + row 1, 3 row 2, 4 row 3 + footer, 5 Zhihu note, 6 row 1 highlighted + why + button turns primary

const FindBody = ({ instant }) => {
  const s = useDemo();
  const wide = useWide();
  const n = useSteps(FIND_T, instant);
  const [typed, done] = useTyping(s.query, 300, 26, instant);
  const refs = useRef({});
  const focusKey = n >= 5 ? "note" : n >= 4 ? "results" : n >= 2 ? "row0" : null;
  useFocus(refs, focusKey, n, instant);

  return (
    <>
      <PageHero title={s.findH1} sub={s.findSub} aside={<Btn primary={n >= 6}>{s.writeEmails}</Btn>}>
        <div className={`flex items-center gap-3 rounded-[8px] border transition-colors duration-300 ${done ? "border-hairline" : "border-ink"} ${wide ? "mt-6 h-14 px-4" : "mt-4 h-11 px-3 sm:h-12"}`}>
          <Search className={`shrink-0 text-body ${wide ? "h-5 w-5" : "h-4 w-4"}`} aria-hidden="true" />
          <p className={`min-w-0 flex-1 truncate text-ink ${wide ? "text-[17px]" : "text-[13px] sm:text-[15px]"}`}>
            {typed}
            {!done && <span className="lp-dot ml-px inline-block h-[1.05em] w-px translate-y-[2px] bg-ink" />}
          </p>
          <span className={`hidden shrink-0 items-center gap-1.5 rounded-[6px] bg-ink px-3 font-medium text-white sm:inline-flex ${wide ? "h-10 text-sm" : "h-8 text-[13px]"}`}>
            {n === 1 ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            {n === 1 ? s.searching : s.search}
          </span>
        </div>
      </PageHero>

      <div className={`flex flex-wrap ${wide ? "gap-6" : "gap-4"}`}>
        <section ref={(el) => { refs.current.results = el; }} className="min-w-0 flex-[3_1_420px] overflow-hidden rounded-panel border border-hairline bg-white">
          <div className={`flex items-baseline justify-between border-b border-hairline ${wide ? "px-5 py-4" : "px-4 py-3"} ${rv(n >= 2)}`}>
            <h2 className={`font-medium tracking-[-0.01em] text-ink ${wide ? "text-lg" : "text-[15px] sm:text-base"}`}>{s.matches}</h2>
            <MonoTag>{s.ranked}</MonoTag>
          </div>
          <ul className="divide-y divide-hairline">
            {s.rows.map((r, i) => {
              const on = n >= 2 + i;
              const top = i === 0;
              return (
                <li
                  key={r.name}
                  ref={(el) => { refs.current[`row${i}`] = el; }}
                  className={`${wide ? "px-5 py-3.5" : "px-4 py-3"} ${top && n >= 6 ? "bg-canvas" : "bg-white"} ${rv(on)}`}
                >
                  <div className="flex items-center gap-3">
                    <span className={`lp-mono w-5 shrink-0 text-xs ${QUIET}`}>{String(i + 1).padStart(2, "0")}</span>
                    <div className="min-w-0 flex-1">
                      <p className={`truncate text-ink ${wide ? "text-[15px]" : "text-[13px] sm:text-[14px]"}`}>
                        {r.name}
                        {r.native && <span className="ml-2 text-body">{r.native}</span>}
                      </p>
                      <p className={`mt-0.5 truncate text-body ${wide ? "text-[13px]" : "text-[12px]"}`}>{s.japan} · {r.contact}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2.5">
                      <span className={`relative hidden h-1.5 overflow-hidden rounded-full bg-fill min-[420px]:block ${wide ? "w-28" : "w-16 sm:w-20"}`}>
                        <span
                          className="absolute inset-y-0 left-0 rounded-full bg-ink transition-[width] duration-700 ease-out motion-reduce:transition-none"
                          style={{ width: on ? `${r.fit}%` : "0%" }}
                        />
                      </span>
                      <span className={`w-7 text-right tabular-nums ${wide ? "text-lg" : "text-[15px]"} text-ink`}>{r.fit}</span>
                    </div>
                  </div>
                  {top && (
                    <p className={`mt-1.5 truncate pl-8 text-body ${wide ? "text-[13px]" : "text-[12px]"} ${rv(n >= 6)}`}>{s.why}</p>
                  )}
                </li>
              );
            })}
          </ul>
          <p className={`border-t border-hairline text-body ${wide ? "px-5 py-3 text-sm" : "px-4 py-2.5 text-[12px] sm:text-[13px]"} ${rv(n >= 4)}`}>{s.more}</p>
        </section>

        <aside
          ref={(el) => { refs.current.note = el; }}
          className={`min-w-0 flex-[1_1_220px] self-start rounded-panel border border-hairline bg-canvas ${wide ? "p-5" : "p-4"} ${rv(n >= 5)}`}
        >
          <p className={`font-medium text-ink ${wide ? "text-[15px]" : "text-[14px]"}`}>{s.zhihuTitle}</p>
          <p className={`mt-2 leading-relaxed text-body ${wide ? "text-[14px]" : "text-[13px]"}`}>{s.zhihuBody}</p>
        </aside>
      </div>
    </>
  );
};

/* ------------------------------------------------------------------ Email */

const EMAIL_T = [300, 800, 1300, 3000, 3700, 4400];
// 1 Spanish card, 2 Chinese card, 3 approve turns primary, 4 sent, 5 reply arrives, 6 proposed slot

const EmailCard = ({ label, to, subject, body, on, wide }) => (
  <div className={`min-w-0 rounded-panel border border-hairline bg-white ${wide ? "p-5" : "p-4"} ${rv(on)}`}>
    <MonoTag>{label}</MonoTag>
    <p className={`mt-3 truncate text-body ${wide ? "text-[13px]" : "text-[12px]"}`}>{to}</p>
    <p className={`mt-1 font-medium text-ink ${wide ? "text-[17px]" : "text-[14px] sm:text-[15px]"}`}>{subject}</p>
    <div className={`mt-2.5 space-y-2 leading-relaxed text-body ${wide ? "text-[14px]" : "text-[12.5px] sm:text-[13px]"}`}>
      {body.map((p) => <p key={p}>{p}</p>)}
    </div>
  </div>
);

const EmailBody = ({ instant }) => {
  const s = useDemo();
  const wide = useWide();
  const n = useSteps(EMAIL_T, instant);
  const refs = useRef({});
  useFocus(refs, n >= 6 ? "slot" : n >= 5 ? "reply" : null, n, instant);
  const sent = n >= 4;

  return (
    <>
      <PageHero
        title={s.emailH1}
        sub={s.emailSub}
        aside={sent ? <Btn><Check className="h-4 w-4" aria-hidden="true" />{s.sent}</Btn> : <Btn primary={n >= 3}>{s.approve}</Btn>}
      />

      <div className={`grid grid-cols-[repeat(auto-fit,minmax(250px,1fr))] ${wide ? "gap-4" : "gap-3"}`}>
        <EmailCard wide={wide} on={n >= 1} label={s.esLabel} to={`${s.to}: ${s.toVal}`} subject={SP_SUBJECT} body={SP_BODY} />
        <EmailCard wide={wide} on={n >= 2} label={s.zhLabel} to={`收件人：${s.toVal}`} subject={ZH_SUBJECT} body={ZH_BODY} />
      </div>

      <section
        ref={(el) => { refs.current.reply = el; }}
        className={`rounded-panel border border-ink bg-white ${wide ? "p-6" : "p-4"} ${rv(n >= 5)}`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className={`font-medium text-ink ${wide ? "text-lg" : "text-[15px]"}`}>{s.replyFrom}</p>
          <span className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-[6px] bg-seal-soft px-2 py-0.5 text-xs text-seal-deep">
            <PhoneCall className="h-3 w-3" aria-hidden="true" />{s.wantsCall}
          </span>
        </div>
        <p className={`mt-2 text-ink ${wide ? "text-[15px]" : "text-[13px] sm:text-[14px]"}`}>{SP_REPLY}</p>
        <p className={`mt-1 text-body ${wide ? "text-[14px]" : "text-[12.5px] sm:text-[13px]"}`}>{s.replyTr}</p>
        <div
          ref={(el) => { refs.current.slot = el; }}
          className={`mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-hairline pt-4 ${rv(n >= 6)}`}
        >
          <div className="flex min-w-0 items-center gap-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-fill text-ink">
              <CalendarClock className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="text-xs text-body">{s.proposed}</p>
              <p className={`text-ink ${wide ? "text-[17px]" : "text-[14px] sm:text-[15px]"}`}>{s.slot}</p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 text-[13px] text-body"><Check className="h-3.5 w-3.5 text-ink" aria-hidden="true" />{s.bothDays}</span>
        </div>
      </section>
    </>
  );
};

/* ------------------------------------------------------------------ Call */

const CALL_T = [700, 1500, 2200, 2900, 3600];
// typing agent (0) -> 1 line 1 -> 2 typing buyer -> 3 line 2 -> 4 typing agent -> 5 line 3 (lesson applied)
const linesShown = (n) => (n >= 5 ? 3 : n >= 3 ? 2 : n >= 1 ? 1 : 0);

const SpeedControl = ({ labels }) => {
  const wide = useWide();
  return (
    <div className="flex rounded-[8px] border border-hairline p-0.5">
      {labels.map((l, i) => (
        <span key={l} className={`inline-flex items-center rounded-[6px] whitespace-nowrap ${wide ? "h-8 px-3 text-sm" : "h-7 px-2 text-[12px] sm:px-2.5 sm:text-[13px]"} ${i === 0 ? "bg-ink text-white" : "text-body"}`}>{l}</span>
      ))}
    </div>
  );
};

const CallBody = ({ instant }) => {
  const s = useDemo();
  const wide = useWide();
  const n = useSteps(CALL_T, instant);
  const clock = useClock(instant ? 47 : 8, instant);
  const refs = useRef({});
  const shown = linesShown(n);
  const typing = !instant && n < 5 && n % 2 === 0;
  const nextWho = CALL_LINES[shown]?.who;
  useFocus(refs, n >= 1 ? `line${shown - 1}` : null, n, instant);
  const applied = shown >= 3;
  const done = [shown >= 1, shown >= 2, shown >= 3, false, false];

  return (
    <>
      <PageHero
        title={s.callH1}
        sub={s.callSub}
        aside={(
          <span className={`inline-flex items-center gap-2 rounded-[8px] border border-hairline bg-white text-ink ${wide ? "h-14 px-5 text-base" : "h-9 px-3 text-[13px] sm:h-10"}`}>
            <span className="lp-dot h-2 w-2 rounded-full bg-seal" aria-hidden="true" />
            {s.live}
            <span className="lp-mono tabular-nums text-body">{clock}</span>
          </span>
        )}
      >
        <div className={`border-t border-hairline ${wide ? "mt-6 pt-5" : "mt-4 pt-3.5"}`}>
          <p className={`text-body ${wide ? "text-sm" : "text-[12px] sm:text-[13px]"}`}>{s.carrying}</p>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {s.lessons.map((l, i) => {
              const on = i === 0 && applied;
              return (
                <span
                  key={l}
                  className={`inline-flex items-center gap-1.5 rounded-[6px] border px-2.5 py-1 transition-colors duration-500 ${wide ? "text-[13px]" : "text-[11.5px] sm:text-[12px]"} ${on ? "border-ink text-ink" : "border-hairline text-body"}`}
                >
                  {on && <Check className="h-3.5 w-3.5 text-seal" aria-hidden="true" />}
                  {l}
                </span>
              );
            })}
          </div>
        </div>
      </PageHero>

      <section className={wide ? "space-y-4" : "space-y-3"}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SectionTitle>{s.transcript}</SectionTitle>
          <SpeedControl labels={s.speed} />
        </div>
        <div className={`flex flex-wrap ${wide ? "gap-4" : "gap-3"}`}>
          <div className="min-w-0 flex-[1_1_380px] rounded-panel border border-hairline bg-canvas">
            <ul className={`flex flex-col gap-3 ${wide ? "p-5" : "p-3 sm:p-4"}`}>
              {CALL_LINES.map((line, i) => {
                const agent = line.who === "agent";
                const on = i < shown;
                return (
                  <li
                    key={line.ja}
                    ref={(el) => { refs.current[`line${i}`] = el; }}
                    className={`flex max-w-[86%] flex-col ${agent ? "self-end items-end" : "self-start items-start"} ${rv(on)}`}
                  >
                    <div className={`rounded-2xl px-4 py-2.5 leading-relaxed break-words ${wide ? "text-[15px]" : "text-[13px] sm:text-[14px]"} ${agent ? "bg-ink text-white" : "bg-white text-ink"}`}>
                      <span className="mb-0.5 block text-[11px] opacity-60">{agent ? s.agentName : s.buyerName}</span>
                      {line.ja}
                      <span className={`mt-1.5 block border-t pt-1.5 opacity-70 ${wide ? "text-[13px]" : "text-[11.5px] sm:text-[12px]"} ${agent ? "border-white/15" : "border-hairline"}`}>
                        {s.lang === "zh" ? line.zh : line.en}
                      </span>
                    </div>
                    {i === 2 && (
                      <span className={`mt-1.5 inline-flex items-center gap-1 text-[12px] text-seal-deep ${rv(on)}`}>
                        <Check className="h-3.5 w-3.5 text-seal" aria-hidden="true" />{s.lessonApplied}
                      </span>
                    )}
                  </li>
                );
              })}
              <li className={`flex h-9 transition-opacity duration-300 ${typing ? "opacity-100" : "opacity-0"} ${nextWho === "buyer" ? "justify-start" : "justify-end"}`} aria-hidden="true">
                <span className={`inline-flex items-center gap-1 rounded-2xl px-4 ${nextWho === "buyer" ? "bg-white" : "bg-ink"}`}>
                  {[0, 1, 2].map((d) => (
                    <span key={d} className={`lp-dot h-1.5 w-1.5 rounded-full ${nextWho === "buyer" ? "bg-ink" : "bg-white"}`} style={{ animationDelay: `${d * 0.2}s` }} />
                  ))}
                </span>
              </li>
            </ul>
          </div>

          <div className={`min-w-0 flex-[1_1_180px] self-start rounded-panel border border-hairline bg-white ${wide ? "p-4" : "p-3.5"}`}>
            <ul className="space-y-2.5">
              {s.checks.map((c, i) => (
                <li key={c} className={`flex items-center gap-2 ${wide ? "text-[13px]" : "text-[12px] sm:text-[13px]"}`}>
                  {done[i]
                    ? <CircleCheck className="h-4 w-4 shrink-0 text-ink" aria-hidden="true" />
                    : <Circle className={`h-4 w-4 shrink-0 ${QUIET}`} aria-hidden="true" />}
                  <span className={`transition-colors duration-300 ${done[i] ? "text-ink" : QUIET}`}>{c}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 border-t border-hairline pt-3 text-[13px] text-body">{s.madeUp}: <span className="text-ink">0</span></p>
          </div>
        </div>
      </section>
    </>
  );
};

/* ------------------------------------------------------------------ Learn */

const LEARN_T = [500, 900, 1400, 2200, 2600, 3100, 3600, 4200];
// 1 applied header, 2 card 1, 3 card 2, 4 playbook header, 5 New row, 6 Stronger row, 7 stats, 8 counters tick

const LearnBody = ({ instant }) => {
  const s = useDemo();
  const wide = useWide();
  const n = useSteps(LEARN_T, instant);
  const refs = useRef({});
  useFocus(refs, n >= 7 ? "stats" : n >= 5 ? "taught" : n >= 2 ? "applied" : null, n, instant);
  const ticked = n >= 8;
  const nums = [ticked ? 22 : 21, ticked ? 7 : 6, 3];

  return (
    <>
      <PageHero title={s.learnH1} sub={s.learnSub} aside={<Btn primary>{s.review}</Btn>} />

      {/* Booked's driving-test report card */}
      <Card>
        <div ref={(el) => { refs.current.applied = el; }}>
          <div className={`flex flex-wrap items-center justify-between gap-3 ${rv(n >= 1)}`}>
            <SectionTitle>{s.appliedH}</SectionTitle>
            <span className={`inline-flex items-center gap-2 rounded-[8px] bg-ink font-medium text-white ${wide ? "h-11 px-4 text-lg" : "h-8 px-3 text-[13px] sm:h-9 sm:text-sm"}`}>
              <BadgeCheck className={wide ? "h-5 w-5" : "h-4 w-4"} aria-hidden="true" /> {s.appliedBadge}
            </span>
          </div>
          <div className={`grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-3 ${wide ? "mt-6" : "mt-4"}`}>
            {s.appliedCards.map((c, i) => (
              <div key={c.quote} className={`rounded-panel border border-hairline ${wide ? "p-4" : "p-3.5"} ${rv(n >= 2 + i)}`}>
                <p className={`flex items-start gap-2 text-ink ${wide ? "text-[15px]" : "text-[13px] sm:text-[14px]"}`}>
                  <CircleCheck className="mt-0.5 h-4 w-4 shrink-0 text-seal" aria-hidden="true" />
                  {c.lesson}
                </p>
                <p className={`mt-2.5 border-l-2 border-hairline pl-3 leading-relaxed text-ink ${wide ? "text-[14px]" : "text-[12.5px] sm:text-[13px]"}`}>「{c.quote}」</p>
                <p className={`mt-1 pl-3.5 text-body ${wide ? "text-[13px]" : "text-[12px]"}`}>{c.tr}</p>
              </div>
            ))}
          </div>
          <p className={`mt-3 text-body ${wide ? "text-sm" : "text-[12px] sm:text-[13px]"} ${rv(n >= 3)}`}>{s.checked}</p>
        </div>
      </Card>

      <Card>
        <div ref={(el) => { refs.current.taught = el; }}>
          <div className={rv(n >= 4)}><SectionTitle>{s.taughtH}</SectionTitle></div>
          <ul className={`divide-y divide-hairline ${wide ? "mt-4" : "mt-3"}`}>
            {s.taught.map((t, i) => (
              <li key={t.text} className={`flex flex-wrap items-start gap-x-3 gap-y-1 py-3 ${rv(n >= 5 + i)}`}>
                <span
                  className={`inline-flex w-[72px] shrink-0 justify-center rounded-[6px] px-2 py-0.5 text-xs ${t.tag === "new" ? "border border-ink text-ink" : "bg-ink text-white"}`}
                >
                  {t.tag === "new" ? s.tagNew : s.tagStronger}
                </span>
                <p className={`min-w-0 flex-1 basis-[220px] text-ink ${wide ? "text-[15px]" : "text-[13px] sm:text-[14px]"}`}>{t.text}</p>
                <MonoTag className="shrink-0 pt-0.5">{t.scope}</MonoTag>
              </li>
            ))}
          </ul>
          <div
            ref={(el) => { refs.current.stats = el; }}
            className={`grid grid-cols-[repeat(auto-fit,minmax(110px,1fr))] gap-3 ${wide ? "mt-5" : "mt-3"} ${rv(n >= 7)}`}
          >
            {s.stats.map((label, i) => (
              <div key={label} className={`rounded-panel border border-hairline ${wide ? "p-4" : "p-3"}`}>
                <p className={`text-body ${wide ? "text-sm" : "text-[12px] sm:text-[13px]"}`}>{label}</p>
                <p className={`mt-1 font-normal leading-none tracking-[-0.03em] tabular-nums text-ink ${wide ? "text-[32px]" : "text-[24px] sm:text-[28px]"}`}>
                  {nums[i]}
                </p>
                {i === 2 && <p className="mt-1.5 truncate text-[11px] text-body">{s.countries}</p>}
              </div>
            ))}
          </div>
        </div>
      </Card>
    </>
  );
};

export const FindPanel = panel(FindBody);
export const EmailPanel = panel(EmailBody);
export const CallPanel = panel(CallBody);
export const LearnPanel = panel(LearnBody);
const PANELS = [FindPanel, EmailPanel, CallPanel, LearnPanel];

/* ------------------------------------------------------------------ window + app frame */

const useIsoLayoutEffect = typeof window !== "undefined" ? useLayoutEffect : useEffect;

// Booked's app-window: chrome bar, then a `height`-tall slice of a `width`-wide canvas scaled to fit
export const AppWindow = ({ label, tag, children, width = 1280, height = 600 }) => {
  const viewport = useRef(null);
  const canvas = useRef(null);
  const [scale, setScale] = useState(0.9);
  const [cam, setCam] = useState({ y: 0, anim: false });

  useIsoLayoutEffect(() => {
    const el = viewport.current;
    if (!el) return undefined;
    const measure = () => el.clientWidth && setScale(el.clientWidth / width);
    measure();
    if (!("ResizeObserver" in window)) return undefined;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [width]);

  const focus = useCallback((el, anim) => {
    const y = panTarget(el, canvas.current, height);
    setCam((c) => ({ y: anim ? Math.max(c.y, y) : y, anim })); // within a run the camera only moves down
  }, [height]);
  const ctx = useMemo(() => ({ wide: true, focus, panY: cam.y, panAnim: cam.anim }), [focus, cam.y, cam.anim]);

  return (
    <div role="img" aria-label={label} className="relative overflow-hidden rounded-xl border border-[rgb(222,226,230)] bg-white">
      <div className="flex h-8 items-center gap-1.5 border-b border-[rgb(232,235,237)] bg-[rgb(248,248,248)] px-3.5" aria-hidden="true">
        <span className="h-2.5 w-2.5 rounded-full bg-[rgb(222,226,230)]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[rgb(222,226,230)]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[rgb(222,226,230)]" />
      </div>
      {tag && (
        <span className="pointer-events-none absolute right-3 top-11 z-10 rounded border border-[rgb(222,226,230)] bg-white px-1.5 py-0.5 lp-mono text-[10px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]" aria-hidden="true">
          {tag}
        </span>
      )}
      <div ref={viewport} aria-hidden="true" className="pointer-events-none relative select-none overflow-hidden" style={{ height: height * scale }}>
        <div
          ref={canvas}
          className={`absolute left-0 top-0 origin-top-left ${cam.anim ? "transition-transform duration-700 ease-out motion-reduce:transition-none" : ""}`}
          style={{ width, transform: `scale(${scale}) translate(0px, ${-cam.y}px)` }}
        >
          <CamCtx.Provider value={ctx}>{children}</CamCtx.Provider>
        </div>
      </div>
    </div>
  );
};

const NAV_ICONS = [LayoutDashboard, Compass, Users, PhoneCall, BookOpen];
const STEP_NAV = [1, 2, 3, 4]; // Find -> Discover, Email -> Contacts, Call -> Calls, Learn -> Playbook

const NavItem = ({ icon: Icon, label, active }) => (
  <span className={`flex h-10 items-center gap-3 rounded-[8px] px-3 text-[15px] ${active ? "bg-fill text-ink" : "text-body"}`}>
    <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
    {label}
  </span>
);

// The 1280 px app (Booked: aside w-60 px-3 py-5; step bar px-8 pt-6, h-12 steps; main space-y-6 px-8 pb-16 pt-8)
export const AppFrame = ({ step = 0, children, onStep }) => {
  const s = useDemo();
  const cam = useContext(CamCtx);
  const y = cam?.panY ?? 0;
  return (
    <div className="flex min-h-[900px] w-full bg-white text-left">
      {/* the sidebar stays put while the page pans (it is sticky in the real app) */}
      <aside
        className={`relative flex h-[900px] w-60 shrink-0 self-start flex-col border-r border-hairline bg-white px-3 py-5 ${cam?.panAnim ? "transition-transform duration-700 ease-out motion-reduce:transition-none" : ""}`}
        style={y ? { transform: `translateY(${y}px)` } : undefined}
      >
        <div className="px-3 pb-6">
          <span className="inline-flex items-center gap-2 text-xl font-medium tracking-[-0.03em] text-ink">
            <Mark size={22} />Txtit
          </span>
          <p className="mt-1 truncate text-sm text-body">{DICT.en.business}</p>
        </div>
        <nav className="flex flex-1 flex-col gap-1">
          {s.nav.map((label, i) => <NavItem key={label} icon={NAV_ICONS[i]} label={label} active={STEP_NAV[step] === i} />)}
        </nav>
        <div className="flex flex-col gap-1 border-t border-hairline pt-3">
          <NavItem icon={Settings2} label={s.settings} />
          <NavItem icon={LogOut} label={s.signOut} />
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="space-y-3 px-8 pt-6">
          <ol className="grid grid-cols-4 gap-2">
            {s.steps.map((label, i) => {
              const state = i < step ? "done" : i === step ? "current" : "next";
              return (
                <li key={label}>
                  <button
                    type="button"
                    tabIndex={-1}
                    onClick={onStep ? () => onStep(i) : undefined}
                    className={`flex h-12 w-full items-center gap-3 rounded-[8px] border px-4 text-base transition-colors duration-300 ${onStep ? "pointer-events-auto cursor-pointer hover:bg-canvas" : ""} ${state === "current" ? "border-ink text-ink" : state === "done" ? "border-hairline text-ink" : `border-hairline ${QUIET}`}`}
                  >
                    <span
                      className={`grid h-6 w-6 shrink-0 place-items-center rounded-full text-sm transition-colors duration-300 ${state === "current" ? "bg-ink text-white" : state === "done" ? "bg-fill text-ink" : "border border-hairline"}`}
                    >
                      {state === "done" ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : i + 1}
                    </span>
                    <span className="truncate">{label}</span>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
        <main className="space-y-6 px-8 pb-16 pt-8">{children}</main>
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ the film */

export default function HeroDemo() {
  const s = useDemo();
  const [reduced] = useState(prefersReduced);
  const [state, setState] = useState({ active: 0, runs: [0, 0, 0, 0] });
  const [paused, setPaused] = useState(false);
  const { active, runs } = state;

  const go = useCallback((i) => {
    setState((st) => ({ active: i, runs: st.runs.map((r, k) => (k === i ? r + 1 : r)) }));
  }, []);

  useEffect(() => {
    if (paused || reduced) return undefined;
    const t = setTimeout(() => go((active + 1) % PANELS.length), SCENE_MS);
    return () => clearTimeout(t);
  }, [active, paused, reduced, go]);

  return (
    <div className="relative" data-testid="product-film" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <div className="relative">
        {PANELS.map((Panel, i) => {
          const on = i === active;
          return (
            <div
              key={s.steps[i]}
              aria-hidden={on ? undefined : "true"}
              className={`transition-opacity duration-700 ease-out motion-reduce:transition-none ${on ? "relative opacity-100" : "pointer-events-none absolute inset-0 opacity-0"}`}
            >
              <AppWindow label={s.windowLabel.replace("{t}", s.steps[i])} tag={s.example}>
                <AppFrame step={i} onStep={go}>
                  <Panel key={runs[i]} instant={reduced} />
                </AppFrame>
              </AppWindow>
            </div>
          );
        })}
      </div>
      <div className="relative mt-5 flex justify-center gap-2" data-testid="film-indicator">
        {s.steps.map((label, i) => (
          <button
            key={label}
            type="button"
            aria-label={label}
            aria-current={i === active ? "step" : undefined}
            onClick={() => go(i)}
            className={`h-1.5 rounded-full transition-[width,background-color] duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2 focus-visible:ring-offset-black ${i === active ? "w-6 bg-white" : "w-1.5 bg-white/30 hover:bg-white/50"}`}
          />
        ))}
      </div>
    </div>
  );
}
