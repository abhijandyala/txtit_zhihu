import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Loader2, Mail, PhoneCall, PlayCircle, Search, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Logo } from "../components/Logo";
import { useAuth } from "../context/AuthContext";
import { errMsg } from "../lib/api";
import { useT } from "../i18n";

const STEPS = [
  { icon: Search, title: "landing.s1.title", body: "landing.s1.body" },
  { icon: Mail, title: "landing.s2.title", body: "landing.s2.body" },
  { icon: PhoneCall, title: "landing.s3.title", body: "landing.s3.body" },
];

// The learning web, animated: your company in the middle, countries and contacts appear, then a lesson learned on
// one call travels along the links to the next call.
const LearningWeb = () => {
  const { t } = useT();
  const N = {
    you: { x: 200, y: 150, r: 17, c: "#0F172A", label: t("landing.you") },
    jp: { x: 95, y: 70, r: 12, c: "#7F77DD", label: t("landing.japan") },
    es: { x: 310, y: 72, r: 12, c: "#7F77DD", label: t("landing.spain") },
    ae: { x: 95, y: 235, r: 12, c: "#7F77DD", label: t("landing.uae") },
    br: { x: 310, y: 232, r: 12, c: "#7F77DD", label: t("landing.brazil") },
    c1: { x: 30, y: 120, r: 7, c: "#1D9E75" },
    c2: { x: 150, y: 22, r: 7, c: "#1D9E75" },
    c3: { x: 370, y: 130, r: 7, c: "#1D9E75" },
    c4: { x: 35, y: 280, r: 7, c: "#1D9E75" },
    lesson: { x: 60, y: 30, r: 8, c: "#D85A30", label: t("landing.lesson") },
  };
  const L = [["you", "jp"], ["you", "es"], ["you", "ae"], ["you", "br"], ["jp", "c1"], ["jp", "c2"], ["es", "c3"], ["ae", "c4"],
    ["c1", "lesson"], ["lesson", "c2"]];
  const order = ["you", "jp", "es", "ae", "br", "c1", "c2", "c3", "c4", "lesson"];
  return (
    <svg viewBox="0 0 400 310" className="h-full w-full" role="img" aria-label={t("landing.webAria")} data-testid="landing-web">
      <style>{`
        .lw-n { opacity: 0; animation: lw-in .5s ease-out forwards; }
        .lw-l { stroke-dasharray: 220; stroke-dashoffset: 220; animation: lw-draw .8s ease-out forwards; }
        @keyframes lw-in { to { opacity: 1; } }
        @keyframes lw-draw { to { stroke-dashoffset: 0; } }
        .lw-glow { animation: lw-pulse 1.6s ease-in-out 3.6s infinite; transform-box: fill-box; transform-origin: center; }
        @keyframes lw-pulse { 0%,100% { opacity: .15; transform: scale(1); } 50% { opacity: .55; transform: scale(1.6); } }
        @media (prefers-reduced-motion: reduce) { .lw-n, .lw-l, .lw-glow { animation: none; opacity: 1; stroke-dashoffset: 0; } }
      `}</style>
      {L.map(([a, b], i) => (
        <line key={i} className="lw-l" x1={N[a].x} y1={N[a].y} x2={N[b].x} y2={N[b].y}
          stroke={a === "c1" || b === "c2" ? "#D85A30" : "#CBD5E1"} strokeWidth={a === "c1" || b === "c2" ? 1.6 : 1.2}
          style={{ animationDelay: `${0.25 + i * 0.18}s` }} />
      ))}
      <circle className="lw-glow" cx={N.lesson.x} cy={N.lesson.y} r={14} fill="#F59E0B" />
      {order.map((k, i) => (
        <g key={k} className="lw-n" style={{ animationDelay: `${i * 0.22}s` }}>
          <circle cx={N[k].x} cy={N[k].y} r={N[k].r} fill={N[k].c} />
          {N[k].label && (
            <text x={N[k].x} y={N[k].y + N[k].r + 14} textAnchor="middle" fontSize={k === "you" ? 12 : 11}
              fontWeight={k === "you" ? 700 : 500} fill="#334155">{N[k].label}</text>
          )}
        </g>
      ))}
      {/* the lesson travels from the call that taught it to the next call */}
      <circle r="4" fill="#F59E0B" opacity="0">
        <set attributeName="opacity" to="1" begin="3.4s" />
        <animateMotion dur="2.4s" begin="3.4s" repeatCount="indefinite" path={`M${N.c1.x},${N.c1.y} L${N.lesson.x},${N.lesson.y} L${N.c2.x},${N.c2.y}`} />
      </circle>
    </svg>
  );
};

const SignIn = () => {
  const { t } = useT();
  const { tryDemo, login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("signin");
  const [busy, setBusy] = useState(null);
  const [form, setForm] = useState({ email: "", password: "", name: "" });
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const run = async (kind, fn) => {
    setBusy(kind);
    try {
      await fn();
      navigate("/today");
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const submit = (e) => {
    e.preventDefault();
    if (mode === "signin") run("email", () => login(form.email, form.password));
    else run("email", () => register(form.email, form.password, form.name));
  };

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <Button
        data-testid="try-demo-button"
        onClick={() => run("demo", tryDemo)}
        disabled={!!busy}
        className="h-12 w-full rounded-xl bg-slate-900 text-base font-semibold text-white hover:bg-slate-800"
      >
        {busy === "demo" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <PlayCircle className="mr-2 h-5 w-5" />}
        {t("landing.tryDemo")}
      </Button>
      <p className="mt-2 text-center text-xs text-slate-500">{t("landing.noSignup")}</p>

      <div className="my-5 flex items-center gap-3 text-xs text-slate-400">
        <span className="h-px flex-1 bg-slate-200" /> {t("landing.orEmail")} <span className="h-px flex-1 bg-slate-200" />
      </div>

      <form onSubmit={submit} className="space-y-3" data-testid="email-form">
        {mode === "register" && (
          <div className="space-y-1.5">
            <Label htmlFor="name">{t("landing.name")}</Label>
            <Input id="name" value={form.name} onChange={set("name")} placeholder={t("landing.namePh")} autoComplete="name" />
          </div>
        )}
        <div className="space-y-1.5">
          <Label htmlFor="email">{t("landing.email")}</Label>
          <Input id="email" type="email" required value={form.email} onChange={set("email")} placeholder="you@company.com" autoComplete="email" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="password">{t("landing.password")}</Label>
          <Input
            id="password"
            type="password"
            required
            minLength={mode === "register" ? 8 : 1}
            value={form.password}
            onChange={set("password")}
            placeholder={mode === "register" ? t("landing.passwordPh") : ""}
            autoComplete={mode === "register" ? "new-password" : "current-password"}
          />
        </div>
        <Button type="submit" variant="outline" disabled={!!busy} className="h-11 w-full rounded-xl font-semibold" data-testid="email-submit">
          {busy === "email" && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          {mode === "signin" ? t("landing.signIn") : t("landing.create")}
        </Button>
      </form>
      <button
        type="button"
        onClick={() => setMode((m) => (m === "signin" ? "register" : "signin"))}
        className="mt-3 w-full text-center text-sm text-teal-700 hover:underline"
        data-testid="toggle-mode"
      >
        {mode === "signin" ? t("landing.toRegister") : t("landing.toSignIn")}
      </button>
    </div>
  );
};

export default function Landing() {
  const { user } = useAuth();
  const { t, lang, setLang } = useT();
  if (user) return <Navigate to="/today" replace />;

  return (
    <div data-testid="landing-page" className="min-h-screen bg-page">
      <header className="border-b border-slate-200/60 bg-white/85">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 md:px-8">
          <Logo />
          <div className="flex items-center gap-4">
            <span className="hidden text-sm text-slate-500 sm:inline">{t("landing.track")}</span>
            <div className="flex items-center gap-1 text-xs" role="group" aria-label="Language / 语言">
              {[
                ["en", "EN"],
                ["zh", "中文"],
              ].map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setLang(k)}
                  aria-pressed={lang === k}
                  data-testid={`landing-lang-${k}`}
                  className={`rounded px-2 py-1 ${lang === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-10 md:px-8 md:py-14">
        <div className="grid gap-10 md:grid-cols-[1.15fr_0.85fr]">
          <section className="flex flex-col justify-center">
            <p className="text-sm font-semibold uppercase tracking-wide text-teal-700" data-testid="landing-eyebrow">{t("landing.eyebrow")}</p>
            <h1 className="mt-2 font-display text-4xl font-bold leading-[1.08] text-slate-900 sm:text-5xl">{t("landing.headline")}</h1>
            <p className="mt-4 max-w-xl text-lg text-slate-600">{t("landing.sub")}</p>
            <ol className="mt-8 grid gap-3 sm:grid-cols-3" data-testid="landing-steps">
              {STEPS.map(({ icon: Icon, title, body }, i) => (
                <li key={title} className="rounded-xl border border-slate-200 bg-white p-4">
                  <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <span className="flex h-6 w-6 items-center justify-center rounded-full bg-teal-50 text-xs text-teal-800">{i + 1}</span>
                    <Icon className="h-4 w-4 text-teal-700" /> {t(title)}
                  </p>
                  <p className="mt-1.5 text-sm text-slate-600">{t(body)}</p>
                </li>
              ))}
            </ol>
          </section>
          <section className="flex flex-col justify-center">
            <SignIn />
          </section>
        </div>

        <div className="mt-12 grid items-center gap-8 md:grid-cols-[1fr_1fr]">
          <div className="h-72 rounded-2xl border border-slate-200 bg-white p-3">
            <LearningWeb />
          </div>
          <div>
            <h2 className="font-display text-2xl font-semibold text-slate-900">{t("landing.learnTitle")}</h2>
            <p className="mt-2 text-slate-600">{t("landing.learnBody")}</p>
            <div className="mt-5 rounded-xl border border-teal-200 bg-teal-50/60 p-4" data-testid="landing-promise">
              <p className="flex items-center gap-2 font-semibold text-teal-900">
                <ShieldCheck className="h-5 w-5" /> {t("landing.promiseTitle")}
              </p>
              <ul className="mt-2 space-y-1 text-sm text-teal-950/80">
                <li>• {t("landing.promise1")}</li>
                <li>• {t("landing.promise2")}</li>
                <li>• {t("landing.promise3")}</li>
              </ul>
            </div>
          </div>
        </div>
      </main>

      <footer className="border-t border-slate-200/70 py-6 text-center text-sm text-slate-500">
        {t("landing.footer")}
      </footer>
    </div>
  );
}
