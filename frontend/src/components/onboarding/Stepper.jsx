import { Check } from "lucide-react";

export const STEPS = ["Your business", "Files", "Customers", "Voice & name", "Plan"];

export const Stepper = ({ step, furthest, completed, onGo }) => (
  <nav data-testid="onboarding-stepper" className="mb-6">
    <div className="mb-3 flex items-center justify-between sm:hidden">
      <p data-testid="stepper-mobile-label" className="text-sm font-semibold text-slate-800">
        Step {step} of {STEPS.length}: {STEPS[step - 1]}
      </p>
    </div>
    <div className="h-1.5 overflow-hidden rounded-full bg-slate-200 sm:hidden">
      <div className="h-full rounded-full bg-teal-600 transition-[width] duration-300" style={{ width: `${(step / STEPS.length) * 100}%` }} />
    </div>
    <ol className="hidden items-center gap-2 sm:flex">
      {STEPS.map((label, i) => {
        const n = i + 1;
        const reachable = completed || n <= furthest;
        const done = completed || n < furthest;
        const active = n === step;
        return (
          <li key={label} className="flex flex-1 items-center gap-2">
            <button
              type="button"
              data-testid={`stepper-step-${n}`}
              disabled={!reachable}
              onClick={() => onGo(n)}
              className={`flex w-full items-center gap-2 rounded-full border px-3 py-2 text-left text-sm font-medium transition-colors duration-150 ${
                active ? "border-slate-900 bg-slate-900 text-white" : reachable ? "border-slate-200 bg-white text-slate-700 hover:border-slate-400" : "border-slate-200 bg-slate-50 text-slate-400"
              }`}
            >
              <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                active ? "bg-white text-slate-900" : done ? "bg-teal-600 text-white" : "bg-slate-200 text-slate-600"}`}>
                {done && !active ? <Check className="h-3 w-3" strokeWidth={3} /> : n}
              </span>
              <span className="truncate">{label}</span>
            </button>
          </li>
        );
      })}
    </ol>
  </nav>
);
