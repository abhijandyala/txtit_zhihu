// "Every market, in its own language" + "Safe by design". Replaces the old feature grid.
// The moving lines are the real first sentences the agent says on a call (backend/calls/brain.py OPENINGS), cut to
// the AI-disclosure part: the one sentence every buyer hears, in their own language.
import { Container, useReveal, useStrings } from "./shared";

const LINES_A = [
  ["日本語", "AIアシスタントのTxtitと申します。この通話は文字起こしされます。", "ja"],
  ["Español", "Le habla Txtit, un asistente de inteligencia artificial. Esta llamada se transcribe.", "es"],
  ["العربية", "معك Txtit، مساعد يعمل بالذكاء الاصطناعي. يتم تفريغ هذه المكالمة نصيًا.", "ar"],
  ["Deutsch", "Hier ist Txtit, ein KI-Assistent. Dieses Gespräch wird transkribiert.", "de"],
  ["Português", "Aqui é Txtit, um assistente de inteligência artificial. Esta chamada está sendo transcrita.", "pt"],
  ["English", "Hi, this is Txtit, an AI assistant. This call is transcribed.", "en"],
];
const LINES_B = [
  ["Français", "Ici Txtit, un assistant d'intelligence artificielle. Cet appel est transcrit.", "fr"],
  ["한국어", "AI 어시스턴트 Txtit입니다. 이 통화는 텍스트로 기록됩니다.", "ko"],
  ["Tiếng Việt", "Tôi là Txtit, trợ lý AI. Cuộc gọi này được ghi lại thành văn bản.", "vi"],
  ["Italiano", "Sono Txtit, un assistente di intelligenza artificiale. Questa chiamata viene trascritta.", "it"],
  ["Bahasa Indonesia", "Saya Txtit, asisten AI. Panggilan ini ditranskripsikan.", "id"],
  ["Türkçe", "Ben Txtit, bir yapay zekâ asistanıyım. Bu görüşme yazıya dökülüyor.", "tr"],
];

const Row = ({ lines, reverse = false, seconds }) => (
  <div className="lp-marquee group relative overflow-hidden py-2" aria-hidden="true">
    <div className={`lp-marquee-track flex w-max gap-4 ${reverse ? "lp-marquee-rev" : ""}`} style={{ animationDuration: `${seconds}s` }}>
      {[...lines, ...lines].map(([name, text, lang], i) => (
        <div key={i} className="w-[min(78vw,460px)] shrink-0 rounded-2xl border border-hairline bg-white px-7 py-6">
          <p className="text-[13px] font-medium text-body">{name}</p>
          <p lang={lang} dir={lang === "ar" ? "rtl" : "ltr"} className="mt-3 text-[22px] leading-[1.35] tracking-[-0.01em] text-ink">{text}</p>
        </div>
      ))}
    </div>
  </div>
);

export default function Markets() {
  const ref = useReveal();
  const s = useStrings({
    en: {
      h2: "Every market, in its own language.",
      sub: "17 languages. Every call opens the same honest way: it's an AI, and the call is transcribed.",
      aria: "The first sentence Txtit says on a call, in twelve languages",
      safeH: "Safe by design",
      safe: [
        ["Says it's an AI", "The first sentence of every call. The call is transcribed."],
        ["Only calls who asked", "A buyer must ask for a call or book a time. No cold calls."],
        ["Their hours", "Weekdays, 9 to 6, in the buyer's own time zone."],
        ["Stop means stop", "One “no” puts them on the do-not-contact list for good."],
        ["No invented facts", "Prices, lead times and certificates come only from you."],
        ["You approve", "Nothing is sent or booked without your click."],
      ],
    },
    zh: {
      h2: "每个市场，都用当地的语言。",
      sub: "支持 17 种语言。每通电话都以同样诚实的方式开场：说明自己是 AI，并告知通话会被转写。",
      aria: "Txtit 在通话中说的第一句话，十二种语言",
      safeH: "安全是设计出来的",
      safe: [
        ["说明自己是 AI", "每通电话的第一句话。通话会被转写。"],
        ["只打给提出请求的人", "买家要先请求通话或约好时间。从不陌生拨打。"],
        ["只在对方的工作时间", "对方当地时间，工作日 9 点到 18 点。"],
        ["说不就不再联系", "对方一句“不要”，就永久进入禁止联系名单。"],
        ["不编造事实", "价格、交期和认证只来自你提供的资料。"],
        ["由你批准", "没有你的点击，什么都不会发出或预约。"],
      ],
    },
  });

  return (
    <section ref={ref} data-testid="markets" className="bg-fog py-24 md:py-32">
      <style>{`
        @keyframes lp-marquee { from { transform: translateX(0); } to { transform: translateX(-50%); } }
        .lp-marquee-track { animation: lp-marquee linear infinite; will-change: transform; }
        .lp-marquee-rev { animation-direction: reverse; }
        .lp-marquee:hover .lp-marquee-track { animation-play-state: paused; }
        .lp-marquee { -webkit-mask-image: linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent);
                      mask-image: linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent); }
        @media (prefers-reduced-motion: reduce) { .lp-marquee-track { animation: none; flex-wrap: wrap; width: auto; } }
      `}</style>

      <Container>
        <div className="lp-reveal grid gap-6 lg:grid-cols-12 lg:items-end">
          <h2 className="text-balance text-[32px] font-medium leading-[1.06] tracking-[-0.03em] text-ink md:text-[56px] lg:col-span-7">{s.h2}</h2>
          <p className="max-w-[460px] text-[17px] leading-relaxed text-body lg:col-span-5 lg:justify-self-end">{s.sub}</p>
        </div>
      </Container>

      <div className="mt-14 space-y-4" role="img" aria-label={s.aria}>
        <Row lines={LINES_A} seconds={70} />
        <Row lines={LINES_B} seconds={80} reverse />
      </div>

      <Container className="mt-24 md:mt-32">
        <div className="lp-reveal">
          <h3 className="text-[28px] font-medium tracking-[-0.02em] text-ink md:text-[36px]">{s.safeH}</h3>
          <ul className="mt-10 grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:grid-cols-3" data-testid="landing-promise">
            {s.safe.map(([t, d]) => (
              <li key={t} className="border-t border-ink/15 pt-6">
                <p className="text-[20px] font-medium tracking-[-0.015em] text-ink">{t}</p>
                <p className="mt-2 max-w-[360px] text-[16px] leading-relaxed text-body">{d}</p>
              </li>
            ))}
          </ul>
        </div>
      </Container>
    </section>
  );
}
