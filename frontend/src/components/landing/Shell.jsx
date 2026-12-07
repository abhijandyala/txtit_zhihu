// The landing page shell, copied from Booked's landing section by section:
// Nav, Hero (+ the black band that holds the product frame), Customer, Impact, Pricing, FinalCta, Footer.
// Note: this app's Tailwind maps rounded-lg/md to a 12px radius, Booked's to 8px/6px, so radii are written as arbitrary values.
import { useLayoutEffect, useRef, useState } from "react";
import { ArrowRight, Check, Loader2, Menu, X } from "lucide-react";
import { Mark, useCycle, useReveal, useStrings } from "./shared";
import { useT } from "../../i18n";

// Seal focus rings. The accent marks actions (primary buttons, focus) and the hero's rotating language, nothing else.
const RING_DARK = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2 focus-visible:ring-offset-black";
const RING_LIGHT = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2 focus-visible:ring-offset-white";

// Primary action: vermilion, on light and on charcoal sections alike
const BTN_SEAL = "inline-flex h-12 items-center rounded-[6px] bg-seal px-6 text-[15px] font-medium text-white transition-colors hover:bg-seal-deep disabled:cursor-wait";

// Section heading: sentence case, 18px medium (no mono eyebrows)
const Label = ({ children, className = "" }) => <h2 className={`text-[18px] font-medium tracking-[-0.01em] text-[rgb(39,41,45)] ${className}`}>{children}</h2>;

const Spinner = () => <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />;

// The brand link: the owner's T mark + "Txtit"
const Brand = ({ light = false, testid }) => (
  <a href="/" data-testid={testid} className={`inline-flex items-center gap-2 rounded-[4px] text-[22px] font-semibold leading-none tracking-[-0.035em] ${light ? `text-white ${RING_DARK}` : `text-[rgb(39,41,45)] ${RING_LIGHT}`}`}>
    <Mark size={21} />
    Txtit
  </a>
);

/* ------------------------------------------------------------------ Nav */

export function Nav({ onDemo, onSignIn, busy, lang, setLang }) {
  const s = useStrings({
    en: { how: "How it works", impact: "Why it matters", pricing: "Pricing", signIn: "Sign in", start: "Get started", menu: "Menu", langGroup: "Language" },
    zh: { how: "工作原理", impact: "为什么重要", pricing: "价格", signIn: "登录", start: "开始使用", menu: "菜单", langGroup: "语言" },
  });
  const [open, setOpen] = useState(false);
  const links = [
    ["#how", s.how, "nav-how-link"],
    ["#impact", s.impact, "nav-impact-link"],
    ["#pricing", s.pricing, "nav-pricing-link"],
  ];
  return (
    <div className="fixed inset-x-0 top-0 z-50 pt-3 sm:pt-4">
      <div className="mx-auto w-full max-w-none px-3 sm:px-8 lg:px-12 2xl:px-16">
        <nav data-testid="landing-nav" className="rounded-[8px] border border-white/10 bg-[rgb(39,41,45)]/85 backdrop-blur-md">
          <div className="flex h-14 items-center justify-between pl-4 pr-2 sm:pl-5">
            <div className="flex items-center gap-10">
              <Brand light testid="brand-logo" />
              <div className="hidden items-center gap-7 md:flex">
                {links.map(([href, label, id]) => (
                  <a key={href} href={href} data-testid={id} className={`rounded-[4px] text-sm text-white/65 transition-colors duration-200 hover:text-white ${RING_DARK}`}>
                    {label}
                  </a>
                ))}
              </div>
            </div>
            <div className="flex items-center gap-1 sm:gap-3">
              {/* EN / 中文: quiet, like the badge's mono label and divider */}
              <div role="group" aria-label={s.langGroup} className="flex items-center gap-1.5 px-1 text-[13px]">
                {[
                  ["en", "EN"],
                  ["zh", "中文"],
                ].map(([k, label], n) => (
                  <span key={k} className="flex items-center gap-1.5">
                    {n > 0 && <span aria-hidden="true" className="h-3 w-px bg-white/15" />}
                    <button
                      type="button"
                      onClick={() => setLang(k)}
                      aria-pressed={lang === k}
                      data-testid={`landing-lang-${k}`}
                      className={`rounded-[4px] px-0.5 transition-colors ${lang === k ? "text-white" : "text-white/45 hover:text-white/80"} ${RING_DARK}`}
                    >
                      {label}
                    </button>
                  </span>
                ))}
              </div>
              <button type="button" onClick={onSignIn} data-testid="header-login-button" className={`hidden rounded-[4px] px-2 text-sm text-white/75 transition-colors hover:text-white sm:block ${RING_DARK}`}>
                {s.signIn}
              </button>
              <button
                type="button"
                onClick={onDemo}
                disabled={!!busy}
                data-testid="nav-get-started"
                className={`inline-flex h-10 items-center rounded-[6px] bg-seal px-4 text-sm font-medium text-white transition-colors hover:bg-seal-deep disabled:cursor-wait ${RING_DARK}`}
              >
                {busy ? <Spinner /> : null}
                {s.start}
              </button>
              <button
                type="button"
                aria-label={s.menu}
                aria-expanded={open}
                onClick={() => setOpen((o) => !o)}
                data-testid="nav-menu-button"
                className={`grid h-10 w-10 place-items-center rounded-[6px] text-white/80 md:hidden ${RING_DARK}`}
              >
                {open ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
              </button>
            </div>
          </div>
          {open && (
            <div className="lp-rise flex flex-col border-t border-white/10 px-2 py-2 md:hidden" data-testid="nav-menu">
              {links.map(([href, label]) => (
                <a key={href} href={href} onClick={() => setOpen(false)} className={`rounded-[6px] px-3 py-2.5 text-[15px] text-white/75 transition-colors hover:text-white ${RING_DARK}`}>
                  {label}
                </a>
              ))}
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  onSignIn?.();
                }}
                className={`rounded-[6px] px-3 py-2.5 text-left text-[15px] text-white/75 transition-colors hover:text-white sm:hidden ${RING_DARK}`}
              >
                {s.signIn}
              </button>
            </div>
          )}
        </nav>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ Hero */

// Booked's rotating name, rotating a language instead: every word sits absolutely in a clipped inline-block;
// the current one is at rest, the previous slides up and out, the rest wait below; the box's width eases to the new word.
function RotatingWord({ words }) {
  const [i] = useCycle(words.length, 2500);
  const idx = i % words.length;
  const n = words.length;
  const measure = useRef([]);
  const [width, setWidth] = useState(null);
  const key = words.join("|");

  useLayoutEffect(() => {
    let alive = true;
    const update = () => {
      const el = measure.current[idx];
      if (alive && el) setWidth(el.offsetWidth);
    };
    update();
    window.addEventListener("resize", update);
    document.fonts?.ready?.then(update);
    return () => {
      alive = false;
      window.removeEventListener("resize", update);
    };
  }, [idx, key]);

  return (
    <span
      aria-hidden="true"
      data-testid="rotating-language"
      className="relative inline-block h-[1.08em] overflow-hidden align-bottom transition-[width] duration-500 ease-out motion-reduce:transition-none"
      style={width ? { width } : undefined}
    >
      {words.map((w, k) => (
        <span key={`m-${w}`} ref={(el) => { measure.current[k] = el; }} className="invisible absolute whitespace-nowrap">
          {w}
        </span>
      ))}
      <span className="invisible whitespace-nowrap">{words[idx]}</span>
      {words.map((w, k) => {
        const pos = k === idx ? "translate-y-0 opacity-100" : k === (idx - 1 + n) % n ? "-translate-y-full opacity-0" : "translate-y-full opacity-0";
        return (
          <span key={w} className={`absolute left-0 top-0 whitespace-nowrap text-seal transition-[opacity,transform] duration-500 ease-out motion-reduce:transition-none ${pos}`}>
            {w}
          </span>
        );
      })}
    </span>
  );
}

export function Hero({ onDemo, onSignIn, busy, children }) {
  const s = useStrings({
    en: {
      event: "Zhihu Hackathon 2026",
      before: "Txtit sells for you in ",
      after: ".",
      words: ["Japanese", "Spanish", "Arabic", "Portuguese", "German", "English"],
      line2: "And gets better with every call.",
      label: "Txtit sells for you in Japanese, Spanish, Arabic, Portuguese, German or English. And gets better with every call.",
      sub: "Your AI export salesperson. It finds real buyers abroad, then emails and calls them in their language.",
      demo: "Try the live demo",
      signIn: "Sign in",
      zh: false,
    },
    zh: {
      event: "知乎黑客松 2026",
      before: "Txtit 用",
      after: "帮你卖货。",
      words: ["日语", "西班牙语", "阿拉伯语", "葡萄牙语", "德语", "英语"],
      line2: "而且越打越会打。",
      label: "Txtit 用日语、西班牙语、阿拉伯语、葡萄牙语、德语或英语帮你卖货。而且越打越会打。",
      sub: "你的 AI 外贸业务员：在海外找到真实买家，用对方的语言发邮件、打电话。",
      demo: "立即体验",
      signIn: "登录",
      zh: true,
    },
  });
  return (
    <>
      <section data-testid="hero" className="relative bg-night pb-16 pt-32 text-white sm:pt-40 md:pb-20 lg:pt-44">
        <div className="mx-auto flex w-full max-w-none flex-col items-center px-5 text-center sm:px-8 lg:px-12 2xl:px-16">
          <button
            type="button"
            onClick={onDemo}
            data-testid="announcement-pill"
            className={`inline-flex h-8 items-center gap-2 rounded-[6px] border border-hairline bg-white/[0.04] px-3 text-[13px] text-white/70 transition-colors hover:text-white ${RING_DARK}`}
          >
            {s.event} <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <h1
            data-testid="hero-title"
            aria-label={s.label}
            className={`mt-7 text-[40px] font-medium leading-[1.08] sm:text-[60px] lg:text-[72px] ${s.zh ? "tracking-[-0.01em]" : "tracking-[-0.03em]"}`}
          >
            <span className="block text-white" aria-hidden="true">
              {s.before}
              <RotatingWord words={s.words} />
              {s.after}
            </span>
            <span className="block text-[rgb(168,168,174)]" aria-hidden="true">
              {s.line2}
            </span>
          </h1>
          <p data-testid="hero-subtitle" className="mt-6 max-w-[600px] text-base leading-relaxed text-[rgb(168,168,174)] md:text-lg">
            {s.sub}
          </p>
          <div className="mt-9 flex flex-col items-center gap-5 sm:flex-row sm:gap-7">
            <button type="button" onClick={onDemo} disabled={!!busy} data-testid="try-demo-button" className={`${BTN_SEAL} ${RING_DARK}`}>
              {busy ? <Spinner /> : null}
              {s.demo}
            </button>
            <button type="button" onClick={onSignIn} data-testid="hero-signin-button" className={`inline-flex items-center gap-1.5 rounded-[4px] text-[15px] text-white/70 transition-colors hover:text-white ${RING_DARK}`}>
              {s.signIn} <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </section>
      {children ? (
        // Booked's product band: black, the frame in a 1200px container with the slow two-tone glow behind it
        <div className="bg-night pb-20 md:pb-28">
          <div className="mx-auto w-full max-w-none px-4 sm:px-8 lg:px-12 2xl:px-16">
            <div className="relative" data-testid="product-film">
              <div
                aria-hidden="true"
                className="lp-glow pointer-events-none absolute -inset-x-10 -top-10 bottom-0 rounded-[48px] opacity-60 blur-3xl"
                style={{ background: "radial-gradient(40% 50% at 30% 40%, rgba(241, 184, 140, 0.3), transparent 70%), radial-gradient(40% 50% at 70% 60%, rgba(122, 164, 184, 0.3), transparent 70%)" }}
              />
              <div className="relative">{children}</div>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}

/* ------------------------------------------------------------------ Customer */

export function Customer() {
  const ref = useReveal();
  const { lang } = useT();
  const s = useStrings({
    en: {
      label: "From a customer of Booked, our first product",
      video: "Chris of CCR Architecture talks about Booked, our first product",
      translation: null,
      note: "Booked is an AI receptionist on the same learn-from-every-call core as Txtit. Its first customer paid within 2 days ($30/month on Stripe).",
    },
    zh: {
      label: "来自我们第一个产品 Booked 的客户",
      video: "CCR Architecture 的 Chris 谈我们的第一个产品 Booked",
      translation: "译文：“她在一个又一个客户之间不断学习，越来越好。”“我只是把文件交给她……不用一遍遍教她我喜欢什么、不喜欢什么。”",
      note: "Booked 是一个 AI 接待员，和 Txtit 用同一套“每通电话都在学习”的核心。它的第一位客户在 2 天内就付了费（Stripe 上每月 30 美元）。",
    },
  });
  return (
    <section ref={ref} data-testid="lp-testimonial" className="bg-fog py-24 md:py-32">
      <div className="mx-auto grid w-full max-w-none grid-cols-1 items-center gap-12 px-5 sm:px-8 lg:px-12 2xl:px-16 lg:grid-cols-12 lg:gap-16">
        <div className="flex justify-center lg:col-span-5 lg:justify-start">
          {/* phone-like frame: 10px ink bezel, 44px outer / 34px inner radius */}
          <div className="w-[300px] rounded-[44px] bg-[rgb(39,41,45)] p-[10px] sm:w-[320px]">
            <video
              controls
              playsInline
              preload="metadata"
              poster="/landing/booked-testimonial.jpg"
              aria-label={s.video}
              className="aspect-[9/16] w-full rounded-[34px] bg-night object-cover"
              data-testid="testimonial-video"
            >
              <source src="/landing/booked-testimonial.mp4" type="video/mp4" />
              <track key={`en-${lang}`} kind="captions" src="/landing/booked-testimonial.vtt" srcLang="en" label="English" default={lang !== "zh"} />
              <track key={`zh-${lang}`} kind="captions" src="/landing/booked-testimonial.zh.vtt" srcLang="zh" label="中文" default={lang === "zh"} />
            </video>
          </div>
        </div>
        <div className="lp-reveal lg:col-span-7">
          <p className="text-[15px] text-[rgb(99,109,122)]">{s.label}</p>
          <blockquote lang="en" className="mt-5 text-[32px] font-medium leading-[1.12] tracking-[-0.03em] text-[rgb(39,41,45)] md:text-[48px]" data-testid="testimonial-quote">
            “She was learning from client to client, and has gotten better over time.”
          </blockquote>
          <p lang="en" className="mt-6 max-w-[520px] text-[17px] leading-relaxed text-[rgb(80,87,97)]">
            “I just gave her the files… I didn&apos;t need to keep teaching her what I like and didn&apos;t like.”
          </p>
          {s.translation ? <p className="mt-3 max-w-[520px] text-[14px] leading-relaxed text-[rgb(99,109,122)]">{s.translation}</p> : null}
          <p className="mt-8 text-[15px] font-medium text-[rgb(39,41,45)]" data-testid="testimonial-attribution">
            Chris · CCR Architecture
          </p>
          <p className="mt-10 max-w-[520px] border-t border-[rgb(232,235,237)] pt-6 text-[14px] leading-relaxed text-[rgb(99,109,122)]" data-testid="testimonial-note">
            {s.note}
          </p>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ Impact */

export function Impact() {
  const ref = useReveal();
  const s = useStrings({
    en: {
      label: "Why it matters",
      stats: [
        ["66", "%", "of buyers choose the product with information in their own language.", "CSA Research, 2020"],
        ["42", " h", "is the average time a company takes to answer a web lead.", "Harvard Business Review, 2011"],
        ["23", "%", "of companies never answer the lead at all.", "Harvard Business Review, 2011"],
      ],
      smallUnit: false,
    },
    zh: {
      label: "为什么重要",
      stats: [
        ["66", "%", "的买家会选择用自己语言介绍的产品。", "CSA Research，2020"],
        ["42", "小时", "是企业回复一条网站询盘的平均用时。", "《哈佛商业评论》，2011"],
        ["23", "%", "的企业从不回复询盘。", "《哈佛商业评论》，2011"],
      ],
      smallUnit: true,
    },
  });
  return (
    <section ref={ref} id="impact" data-testid="stats" className="scroll-mt-24 bg-fog py-24 md:py-32">
      <div className="mx-auto w-full max-w-none px-5 sm:px-8 lg:px-12 2xl:px-16">
        <Label>{s.label}</Label>
        <div className="mt-10 grid grid-cols-1 border-y border-[rgb(222,226,230)] md:grid-cols-3">
          {s.stats.map(([num, unit, text, source], k) => (
            <div
              key={source + k}
              data-testid={`stat-${k + 1}`}
              className={`lp-reveal py-10 md:px-10 md:py-14 ${k === 0 ? "md:pl-0" : "border-t border-[rgb(222,226,230)] md:border-l md:border-t-0"}`}
            >
              <p className="whitespace-nowrap text-[80px] font-medium leading-[0.9] tracking-[-0.05em] text-[rgb(39,41,45)] lg:text-[112px]">
                {num}
                {/* Chinese units (小时) would not fit at 112px, so they drop to a smaller size; % and h stay full size like Booked's */}
                {unit === "%" || !s.smallUnit ? unit : <span className="ml-2 text-[32px] tracking-[-0.01em] lg:text-[44px]">{unit}</span>}
              </p>
              <p className="mt-6 max-w-[280px] text-[16px] leading-relaxed text-[rgb(80,87,97)]">{text}</p>
              <p className="lp-mono mt-4 text-[11px] uppercase tracking-[0.08em] text-[rgb(168,168,174)]">{source}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ Pricing */

export function Pricing({ onDemo, busy }) {
  const ref = useReveal();
  const s = useStrings({
    en: {
      label: "Pricing",
      from: "From",
      per: "/month",
      line: "One plan, everything included. Cancel any time.",
      features: [
        "Buyer research in any country",
        "First emails in their language",
        "Calls in their working hours",
        "Practice calls with AI buyers",
        "Daily briefing in Chinese",
        "Playbook with Obsidian export",
      ],
      cta: "Get started",
      foot: "Free to try during Zhihu Hackathon judging.",
    },
    zh: {
      label: "价格",
      from: null,
      per: "/月起",
      line: "一个方案，包含全部功能，随时可取消。",
      features: ["任意国家的买家调研", "用对方语言写首封邮件", "在对方工作时间打电话", "先和 AI 买家练习通话", "中文每日简报", "经验手册，可导出到 Obsidian"],
      cta: "开始使用",
      foot: "知乎黑客松评审期间免费试用。",
    },
  });
  return (
    <section ref={ref} id="pricing" data-testid="pricing" className="scroll-mt-24 bg-[#E4E7EB] py-24 md:py-32">
      <div className="lp-reveal mx-auto flex w-full max-w-[760px] flex-col items-center px-5 text-center sm:px-8 lg:px-12 2xl:px-16" data-testid="plan-card">
        <Label>{s.label}</Label>
        <p className="mt-6 flex items-baseline gap-2 text-[rgb(39,41,45)]">
          {s.from ? <span className="text-[18px] text-[rgb(80,87,97)]">{s.from}</span> : null}
          <span className="text-[96px] font-medium leading-none tracking-[-0.05em] md:text-[128px]" data-testid="plan-price">
            ¥399
          </span>
          <span className="text-[18px] text-[rgb(80,87,97)]">{s.per}</span>
        </p>
        <p className="mt-4 text-[17px] text-[rgb(80,87,97)]">{s.line}</p>
        <ul className="mt-10 flex flex-wrap justify-center gap-x-6 gap-y-3">
          {s.features.map((f) => (
            <li key={f} className="flex items-center gap-2 text-[14px] text-[rgb(39,41,45)]">
              <Check className="h-4 w-4 text-[rgb(99,109,122)]" aria-hidden="true" />
              {f}
            </li>
          ))}
        </ul>
        <button type="button" onClick={onDemo} disabled={!!busy} data-testid="pricing-cta-button" className={`mt-12 ${BTN_SEAL} ${RING_LIGHT}`}>
          {busy ? <Spinner /> : null}
          {s.cta}
        </button>
        <p className="mt-4 text-[13px] text-[rgb(99,109,122)]" data-testid="pricing-note">
          {s.foot}
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ Final CTA */

export function FinalCta({ onDemo, busy }) {
  const ref = useReveal();
  const s = useStrings({
    en: { title: "See Txtit call a buyer", cta: "Try the live demo" },
    zh: { title: "看 Txtit 给买家打电话", cta: "立即体验" },
  });
  return (
    <section ref={ref} data-testid="final-cta" className="relative overflow-hidden bg-night py-28 text-white md:py-36">
      <div
        aria-hidden="true"
        className="lp-glow pointer-events-none absolute inset-0 opacity-40 blur-3xl"
        style={{ background: "radial-gradient(35% 60% at 35% 50%, rgba(241, 184, 140, 0.28), transparent 70%), radial-gradient(35% 60% at 65% 50%, rgba(122, 164, 184, 0.3), transparent 70%)" }}
      />
      <div className="lp-reveal relative mx-auto flex w-full max-w-none flex-col items-center px-5 text-center sm:px-8 lg:px-12 2xl:px-16">
        <h2 className="text-[36px] font-medium leading-[1.05] tracking-[-0.03em] md:text-[56px]">{s.title}</h2>
        <div className="mt-9">
          <button type="button" onClick={onDemo} disabled={!!busy} data-testid="final-cta-button" className={`${BTN_SEAL} ${RING_DARK}`}>
            {busy ? <Spinner /> : null}
            {s.cta}
          </button>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ Footer */

export function Footer({ lang, setLang }) {
  const s = useStrings({
    en: { made: "Made for Zhihu Hackathon S3 · 2026", product: "Product", how: "How it works", pricing: "Pricing", language: "Language", demo: "Demo data is made up." },
    zh: { made: "为知乎黑客松 S3 打造 · 2026", product: "产品", how: "工作原理", pricing: "价格", language: "语言", demo: "演示数据均为虚构。" },
  });
  const link = `rounded-[4px] text-[14px] transition-colors hover:text-[rgb(39,41,45)] ${RING_LIGHT}`;
  return (
    <footer data-testid="footer" className="bg-fog pb-10 pt-16">
      <div className="mx-auto w-full max-w-none px-5 sm:px-8 lg:px-12 2xl:px-16">
        <div className="flex flex-col justify-between gap-10 sm:flex-row">
          <div>
            <Brand testid="footer-brand" />
            <p className="mt-3 text-[13px] text-[rgb(168,168,174)]">{s.made}</p>
          </div>
          <div className="flex gap-16">
            <div>
              <p className="text-[13px] font-medium text-[rgb(39,41,45)]">{s.product}</p>
              <ul className="mt-4 space-y-2.5">
                <li>
                  <a href="#how" data-testid="footer-how-link" className={`${link} text-[rgb(80,87,97)]`}>
                    {s.how}
                  </a>
                </li>
                <li>
                  <a href="#pricing" data-testid="footer-pricing-link" className={`${link} text-[rgb(80,87,97)]`}>
                    {s.pricing}
                  </a>
                </li>
              </ul>
            </div>
            <div>
              <p className="text-[13px] font-medium text-[rgb(39,41,45)]">{s.language}</p>
              <ul className="mt-4 space-y-2.5" role="group" aria-label={s.language}>
                {[
                  ["en", "English"],
                  ["zh", "中文"],
                ].map(([k, label]) => (
                  <li key={k}>
                    <button
                      type="button"
                      onClick={() => setLang(k)}
                      aria-pressed={lang === k}
                      data-testid={`footer-lang-${k}`}
                      className={`${link} ${lang === k ? "text-[rgb(39,41,45)]" : "text-[rgb(80,87,97)]"}`}
                    >
                      {label}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
        <div className="mt-14 flex flex-col justify-between gap-2 border-t border-[rgb(232,235,237)] pt-6 text-[12px] text-[rgb(168,168,174)] sm:flex-row">
          <span>© 2026 Txtit</span>
          <span data-testid="demo-data-note">
            {s.demo}
          </span>
        </div>
      </div>
    </footer>
  );
}
