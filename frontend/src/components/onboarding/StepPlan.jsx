import { useState } from "react";
import { BadgeCheck, Loader2, AlertTriangle, RotateCcw, CreditCard } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { StepCard, PrimaryButton, GhostButton } from "./Shell";

const BADGES = { monthly_99: "Most popular", per_job_10: "Pay as you grow", founding_19: "Limited spots" };

export const PlanStatus = ({ plan }) => {
  if (plan.status === "paid")
    return (
      <span data-testid="plan-status" className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
        <BadgeCheck className="h-3.5 w-3.5" /> Paid · {plan.label}
      </span>
    );
  if (plan.status === "active")
    return <span data-testid="plan-status" className="inline-flex rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">Billed $10 per booked job</span>;
  return <span data-testid="plan-status" className="inline-flex rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-semibold text-slate-600">Not paid</span>;
};

const PlanCard = ({ p, plan, busy, onPick }) => {
  const selected = plan.plan_id === p.id && ["paid", "active"].includes(plan.status);
  const cta = p.mode ? (selected ? "Paid" : `Pay ${p.label.split(" ")[0]}`) : selected ? "Selected" : "Choose this plan";
  return (
    <div data-testid={`plan-card-${p.id}`} className={`lift flex flex-col rounded-2xl border p-5 ${selected ? "border-teal-600 bg-teal-50/50 ring-1 ring-teal-600" : "border-slate-200 bg-white hover:shadow-md"}`}>
      <span className="w-fit rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">{BADGES[p.id]}</span>
      <p className="mt-4 font-display text-2xl font-extrabold tracking-tight text-slate-900">{p.label}</p>
      <p className="mt-1 flex-1 text-sm text-slate-500">{p.description}</p>
      {selected ? <div className="mt-5"><PlanStatus plan={plan} /></div> : (
        <PrimaryButton onClick={() => onPick(p.id)} loading={busy === p.id} disabled={!!busy} data-testid={`plan-select-${p.id}`} className="mt-5 sm:w-full">
          {p.mode && <CreditCard className="mr-2 h-4 w-4" />}{cta}
        </PrimaryButton>
      )}
    </div>
  );
};

export const StepPlan = ({ business, plans, checking, onBusiness, onBack, onFinish }) => {
  const [busy, setBusy] = useState(null);
  const [finishing, setFinishing] = useState(false);
  const plan = business.plan;
  const ready = ["paid", "active"].includes(plan.status);

  const pick = async (planId) => {
    setBusy(planId);
    try {
      const { data } = await api.post("/payments/checkout", { plan_id: planId, origin_url: window.location.origin });
      if (data.checkout_url) {
        window.location.href = data.checkout_url;
        return;
      }
      onBusiness(data.business);
      setBusy(null);
    } catch (e) {
      toast.error(errMsg(e));
      setBusy(null);
    }
  };

  const finish = async () => {
    setFinishing(true);
    try {
      await onFinish();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setFinishing(false);
    }
  };

  return (
    <StepCard testId="step-plan" eyebrow="Step 5" title="Pick your plan"
      subtitle="Test mode: no real money moves. Use card 4242 4242 4242 4242, any future date, any CVC."
      footer={<><GhostButton onClick={onBack} data-testid="plan-back-button">Back</GhostButton>
        <PrimaryButton onClick={finish} loading={finishing} disabled={!ready || checking} data-testid="finish-setup-button">Finish setup</PrimaryButton></>}>
      {checking && (
        <div data-testid="payment-checking" className="mb-5 flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
          <Loader2 className="h-4 w-4 animate-spin" /> Checking your payment with Stripe...
        </div>
      )}
      {!checking && plan.status === "not_completed" && (
        <div data-testid="payment-not-completed" className="mb-5 flex flex-col gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <span className="flex items-center gap-2 text-sm font-semibold text-amber-800"><AlertTriangle className="h-4 w-4" /> Payment not completed</span>
          <button type="button" onClick={() => pick(plan.plan_id)} disabled={!!busy} data-testid="payment-try-again-button"
            className="inline-flex items-center justify-center gap-1.5 rounded-full bg-amber-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-amber-700">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RotateCcw className="h-4 w-4" />} Try again
          </button>
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        {plans.map((p) => <PlanCard key={p.id} p={p} plan={plan} busy={busy} onPick={pick} />)}
      </div>
    </StepCard>
  );
};
