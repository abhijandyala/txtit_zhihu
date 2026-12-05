import { Wrench } from "lucide-react";

export const Logo = () => (
  <div data-testid="brand-logo" className="flex items-center gap-2">
    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-teal-300">
      <Wrench className="h-4 w-4" strokeWidth={2.5} />
    </span>
    <span className="font-display text-xl font-extrabold tracking-tight text-slate-900">Booked</span>
  </div>
);
