import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { ArrowRight, Loader2, PlayCircle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Logo } from "../components/Logo";
import { useAuth } from "../context/AuthContext";
import { errMsg } from "../lib/api";

const STEPS = [
  { title: "Finds people you never knew", zh: "发现你从未想到的人脉" },
  { title: "Emails them first, in their language", zh: "用对方的语言先发邮件" },
  { title: "Books a call across time zones", zh: "跨时区预约通话" },
  { title: "Calls them, and learns from every call", zh: "通话，并从每一次通话中学习" },
];

// A small static picture of the playbook web: countries, contacts and lessons.
const MiniWeb = () => {
  const nodes = [
    { x: 160, y: 130, r: 16, c: "#94A3B8", t: "You" },
    { x: 70, y: 60, r: 12, c: "#7F77DD", t: "Japan" },
    { x: 255, y: 60, r: 12, c: "#7F77DD", t: "Spain" },
    { x: 70, y: 205, r: 12, c: "#7F77DD", t: "UAE" },
    { x: 255, y: 205, r: 12, c: "#7F77DD", t: "Brazil" },
    { x: 20, y: 120, r: 7, c: "#1D9E75" },
    { x: 300, y: 125, r: 7, c: "#1D9E75" },
    { x: 140, y: 30, r: 6, c: "#D85A30" },
    { x: 190, y: 245, r: 6, c: "#639922" },
    { x: 310, y: 20, r: 6, c: "#639922" },
  ];
  const links = [[0, 1], [0, 2], [0, 3], [0, 4], [1, 5], [2, 6], [1, 7], [4, 8], [2, 9], [3, 5]];
  return (
    <svg viewBox="0 0 330 270" className="h-full w-full" role="img" aria-label="A web of countries, contacts and lessons">
      {links.map(([a, b], i) => (
        <line key={i} x1={nodes[a].x} y1={nodes[a].y} x2={nodes[b].x} y2={nodes[b].y} stroke="#CBD5E1" strokeWidth="1.2" />
      ))}
      {nodes.map((n, i) => (
        <g key={i}>
          <circle cx={n.x} cy={n.y} r={n.r} fill={n.c} />
          {n.t && (
            <text x={n.x} y={n.y + n.r + 14} textAnchor="middle" fontSize="11" fill="#475569">
              {n.t}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
};

const SignIn = () => {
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
      navigate("/playbook");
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
        Try demo · 立即体验
      </Button>
      <p className="mt-2 text-center text-xs text-slate-500">No sign-up. Opens a demo account with sample data.</p>

      <div className="my-5 flex items-center gap-3 text-xs text-slate-400">
        <span className="h-px flex-1 bg-slate-200" /> or use your email <span className="h-px flex-1 bg-slate-200" />
      </div>

      <form onSubmit={submit} className="space-y-3" data-testid="email-form">
        {mode === "register" && (
          <div className="space-y-1.5">
            <Label htmlFor="name">Name</Label>
            <Input id="name" value={form.name} onChange={set("name")} placeholder="Li Wei" autoComplete="name" />
          </div>
        )}
        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" required value={form.email} onChange={set("email")} placeholder="you@company.com" autoComplete="email" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            required
            minLength={mode === "register" ? 8 : 1}
            value={form.password}
            onChange={set("password")}
            placeholder={mode === "register" ? "At least 8 characters" : ""}
            autoComplete={mode === "register" ? "new-password" : "current-password"}
          />
        </div>
        <Button type="submit" variant="outline" disabled={!!busy} className="h-11 w-full rounded-xl font-semibold" data-testid="email-submit">
          {busy === "email" && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          {mode === "signin" ? "Sign in" : "Create account"}
        </Button>
      </form>
      <button
        type="button"
        onClick={() => setMode((m) => (m === "signin" ? "register" : "signin"))}
        className="mt-3 w-full text-center text-sm text-teal-700 hover:underline"
        data-testid="toggle-mode"
      >
        {mode === "signin" ? "New here? Create an account" : "Have an account? Sign in"}
      </button>
    </div>
  );
};

export default function Landing() {
  const { user } = useAuth();
  if (user) return <Navigate to="/playbook" replace />;

  return (
    <div data-testid="landing-page" className="min-h-screen bg-page">
      <header className="border-b border-slate-200/60 bg-white/85">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 md:px-8">
          <Logo />
          <span className="text-sm text-slate-500">Zhihu Hackathon S3 · Track 3</span>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-10 px-5 py-12 md:grid-cols-[1.15fr_0.85fr] md:px-8 md:py-16">
        <section className="flex flex-col justify-center">
          <h1 className="font-display text-4xl font-bold leading-[1.08] text-slate-900 sm:text-5xl">
            Your AI salesperson for the world. It gets better every call.
          </h1>
          <p className="mt-3 text-lg text-teal-800">走向全球的 AI 销售：每一次通话都更懂你的客户。</p>
          <ul className="mt-8 space-y-3">
            {STEPS.map((s, i) => (
              <li key={s.title} className="flex items-start gap-3">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-teal-50 text-xs font-semibold text-teal-800">
                  {i + 1}
                </span>
                <span>
                  <span className="font-medium text-slate-900">{s.title}</span>
                  <span className="ml-2 text-sm text-slate-500">{s.zh}</span>
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-8 hidden h-56 w-full max-w-md rounded-2xl border border-slate-200 bg-white p-3 md:block">
            <MiniWeb />
          </div>
          <p className="mt-3 hidden items-center gap-1 text-sm text-slate-500 md:flex">
            The playbook: every call adds lessons by person, company and country <ArrowRight className="h-3.5 w-3.5" />
          </p>
        </section>
        <section className="flex flex-col justify-center">
          <SignIn />
        </section>
      </main>

      <footer className="border-t border-slate-200/70 py-6 text-center text-sm text-slate-500">
        Bridge 出海 · Built for Zhihu Hackathon S3. Demo data is made up.
      </footer>
    </div>
  );
}
