import { useNavigate } from "react-router-dom";
import { ArrowRight, PhoneCall, GraduationCap, ShieldCheck, Check } from "lucide-react";
import { Button } from "../components/ui/button";
import { Logo } from "../components/Logo";
import { useAuth, startLogin } from "../context/AuthContext";

const HERO_IMG =
  "https://static.prod-images.emergentagent.com/jobs/4b118230-4626-4d3a-9b79-b0b851214267/images/4a5aa463b6bf19731c866c3ea9be97514b2cc5a77bdc2afe2923434b07c96c54.jpeg";

const STEPS = [
  { icon: PhoneCall, title: "Tell us about your shop", body: "Your website, price list and customer list. About 3 minutes.", tag: null },
  { icon: GraduationCap, title: "Ava practices first", body: "She rehearses with pretend customers and has to pass a driving test.", tag: "Coming soon" },
  { icon: ShieldCheck, title: "Then she goes live", body: "Only after passing does Ava call real customers and book jobs.", tag: "Coming soon" },
];

const PLANS = [
  { label: "$99/month", note: "Unlimited calls and bookings" },
  { label: "$10 per booked job", note: "Nothing to pay today" },
  { label: "$19 founding member", note: "One-time, for early supporters" },
];

const Hero = ({ onStart, loggedIn }) => (
  <section className="mx-auto grid max-w-6xl gap-10 px-5 pb-16 pt-10 md:grid-cols-[1.1fr_0.9fr] md:px-8 md:pt-16 lg:gap-16">
    <div className="flex flex-col justify-center">
      <span className="rise rise-1 mb-5 inline-flex w-fit items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
        <span className="h-1.5 w-1.5 rounded-full bg-teal-600" /> Built for plumbers and small trade shops
      </span>
      <h1 className="rise rise-2 font-display text-4xl font-extrabold leading-[1.05] tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
        An AI salesperson that calls back your customers and books the job.
      </h1>
      <p className="rise rise-3 mt-6 max-w-xl text-base leading-relaxed text-slate-600 md:text-lg">
        Ava learns your prices and your way of talking. She practices until she passes a driving test. Only then do you let her call real customers.
      </p>
      <div className="rise rise-4 mt-8 flex flex-wrap items-center gap-4">
        <Button data-testid="get-started-button" onClick={onStart} className="lift h-12 rounded-full bg-slate-900 px-7 text-base font-semibold text-white hover:bg-slate-800">
          {loggedIn ? "Continue setup" : "Get started"} <ArrowRight className="ml-2 h-4 w-4" />
        </Button>
        <span className="text-sm text-slate-500">Free to set up. Sign in with Google.</span>
      </div>
    </div>
    <div className="rise rise-3 relative">
      <div className="absolute -left-4 -top-4 hidden h-full w-full rounded-3xl border-2 border-dashed border-teal-300/70 md:block" />
      <img src={HERO_IMG} alt="A plumber checking his phone beside his van" className="relative aspect-[4/5] w-full rounded-3xl object-cover shadow-xl md:max-h-[560px]" />
      <div className="absolute bottom-5 left-5 right-5 rounded-2xl border border-white/40 bg-white/80 p-4 shadow-lg backdrop-blur-md">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Ava, just now</p>
        <p className="mt-1 text-sm font-medium text-slate-800">"Booked Sarah for Tuesday 9am, water heater flush."</p>
      </div>
    </div>
  </section>
);

const HowItWorks = () => (
  <section className="border-y border-slate-200/70 bg-white">
    <div className="mx-auto max-w-6xl px-5 py-16 md:px-8">
      <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">How it works</h2>
      <div className="mt-10 grid gap-6 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <div key={s.title} data-testid={`how-step-${i + 1}`} className="lift rounded-2xl border border-slate-200 bg-slate-50/60 p-6 hover:shadow-md">
            <div className="flex items-center justify-between">
              <s.icon className="h-6 w-6 text-teal-700" />
              {s.tag && <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">{s.tag}</span>}
            </div>
            <p className="mt-5 text-xs font-semibold uppercase tracking-wider text-slate-400">Step {i + 1}</p>
            <h3 className="mt-1 text-lg font-semibold text-slate-900">{s.title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">{s.body}</p>
          </div>
        ))}
      </div>
    </div>
  </section>
);

const Pricing = () => (
  <section className="mx-auto max-w-6xl px-5 py-16 md:px-8">
    <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">Simple plans</h2>
    <p className="mt-2 text-base text-slate-600">Pick one during setup. Change any time.</p>
    <div className="mt-8 grid gap-4 md:grid-cols-3">
      {PLANS.map((p) => (
        <div key={p.label} className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-white p-5">
          <Check className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" />
          <div>
            <p className="font-display text-xl font-bold text-slate-900">{p.label}</p>
            <p className="text-sm text-slate-500">{p.note}</p>
          </div>
        </div>
      ))}
    </div>
  </section>
);

export default function Landing() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const onStart = () => (user ? navigate("/onboarding") : startLogin());

  return (
    <div data-testid="landing-page" className="relative min-h-screen bg-page">
      <header className="sticky top-0 z-50 border-b border-slate-200/60 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 md:px-8">
          <Logo />
          <Button data-testid="header-login-button" variant="outline" onClick={onStart} className="rounded-full border-slate-300 font-semibold">
            {user ? "Open setup" : "Sign in"}
          </Button>
        </div>
      </header>
      <Hero onStart={onStart} loggedIn={!!user} />
      <HowItWorks />
      <Pricing />
      <footer className="border-t border-slate-200/70 py-8 text-center text-sm text-slate-500">
        Booked, made for VibeCon SF 2026. All demo data is made up.
      </footer>
    </div>
  );
}
