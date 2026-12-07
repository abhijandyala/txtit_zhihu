import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Loader2, PlayCircle } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Dialog, DialogContent, DialogTitle } from "../components/ui/dialog";
import { useAuth } from "../context/AuthContext";
import { errMsg } from "../lib/api";
import { useT } from "../i18n";
import "../components/landing/landing.css";
import HeroFilm from "../components/landing/HeroFilm";
import Learning from "../components/landing/Learning";
import SceneFind from "../components/landing/SceneFind";
import SceneEmail from "../components/landing/SceneEmail";
import SceneCall from "../components/landing/SceneCall";
import SceneLearn from "../components/landing/SceneLearn";
import HowItWorks from "../components/landing/HowItWorks";
import { RealCalls } from "../components/landing/Everything";
import Markets from "../components/landing/Markets";
import { Customer, FinalCta, Footer, Hero, Impact, Nav, Pricing } from "../components/landing/Shell";

// The landing page, built in the layout of Booked's site (our first product) with Txtit's content and its accent
// colour, vermilion ("seal"). Sections live in components/landing/.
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
    <div>
      <Button
        data-testid="signin-demo-button"
        onClick={() => run("demo", tryDemo)}
        disabled={!!busy}
        className="h-12 w-full rounded-xl bg-black text-base font-semibold text-white hover:bg-neutral-800"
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
        className="mt-3 w-full text-center text-sm text-neutral-600 hover:underline"
        data-testid="toggle-mode"
      >
        {mode === "signin" ? t("landing.toRegister") : t("landing.toSignIn")}
      </button>
    </div>
  );
};


export default function Landing() {
  const { user, tryDemo } = useAuth();
  const { t, lang, setLang } = useT();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [signIn, setSignIn] = useState(false);
  if (user) return <Navigate to="/today" replace />;

  const onDemo = async () => {
    setBusy(true);
    try {
      await tryDemo();
      navigate("/today");
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  const onSignIn = () => setSignIn(true);

  return (
    <div data-testid="landing-page" className="lp-root min-h-screen bg-fog antialiased">
      <Nav onDemo={onDemo} onSignIn={onSignIn} busy={busy} lang={lang} setLang={setLang} />
      <main>
        <Hero onDemo={onDemo} onSignIn={onSignIn} busy={busy}>
          <HeroFilm />
        </Hero>
        <Learning />
        <HowItWorks visuals={[<SceneFind key="f" />, <SceneEmail key="e" />, <SceneCall key="c" />, <SceneLearn key="l" />]} />
        <Markets />
        <RealCalls />
        <Customer />
        <Impact />
        <Pricing onDemo={onDemo} busy={busy} />
        <FinalCta onDemo={onDemo} busy={busy} />
      </main>
      <Footer lang={lang} setLang={setLang} />

      <Dialog open={signIn} onOpenChange={setSignIn}>
        <DialogContent className="lp-root max-w-md">
          <DialogTitle>{t("lp.signin.title")}</DialogTitle>
          <SignIn />
        </DialogContent>
      </Dialog>
    </div>
  );
}
