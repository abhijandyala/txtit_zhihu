import { Globe } from "lucide-react";

export const Logo = ({ compact = false }) => (
  <div data-testid="brand-logo" className="flex items-center gap-2">
    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-teal-300">
      <Globe className="h-4 w-4" strokeWidth={2.5} />
    </span>
    {!compact && (
      <span className="font-display text-xl font-bold text-slate-900">
        Bridge <span className="text-teal-700">出海</span>
      </span>
    )}
  </div>
);
