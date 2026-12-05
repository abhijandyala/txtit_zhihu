import { Check, Loader2, CloudOff } from "lucide-react";
import { Button } from "../ui/button";
import { Logo } from "../Logo";

export const StepCard = ({ testId, eyebrow, title, subtitle, children, footer }) => (
  <section data-testid={testId} className="rise rounded-2xl border border-slate-200/80 bg-white shadow-[0_10px_30px_-5px_rgba(15,23,42,0.08)]">
    <div className="p-5 sm:p-8">
      {eyebrow && <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">{eyebrow}</p>}
      <h1 className="mt-1 font-display text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>
      {subtitle && <p className="mt-2 text-sm leading-relaxed text-slate-600 sm:text-base">{subtitle}</p>}
      <div className="mt-6 sm:mt-8">{children}</div>
    </div>
    {footer && (
      <div className="flex flex-col-reverse gap-3 border-t border-slate-100 bg-slate-50/60 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-8">
        {footer}
      </div>
    )}
  </section>
);

export const PrimaryButton = ({ children, loading, className = "", ...props }) => (
  <Button {...props} disabled={loading || props.disabled}
    className={`lift h-11 w-full rounded-full bg-slate-900 px-6 font-semibold text-white hover:bg-slate-800 sm:w-auto ${className}`}>
    {loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
    {children}
  </Button>
);

export const GhostButton = ({ children, className = "", ...props }) => (
  <Button variant="ghost" {...props} className={`h-11 w-full rounded-full font-semibold text-slate-600 sm:w-auto ${className}`}>
    {children}
  </Button>
);

const SaveIndicator = ({ state }) => {
  if (state === "saving")
    return <span data-testid="save-indicator" className="flex items-center gap-1.5 text-xs text-slate-500"><Loader2 className="h-3.5 w-3.5 animate-spin" />Saving</span>;
  if (state === "error")
    return <span data-testid="save-indicator" className="flex items-center gap-1.5 text-xs text-red-600"><CloudOff className="h-3.5 w-3.5" />Not saved</span>;
  if (state === "saved")
    return <span data-testid="save-indicator" className="flex items-center gap-1.5 text-xs text-emerald-700"><Check className="h-3.5 w-3.5" />Saved</span>;
  return <span data-testid="save-indicator" className="text-xs text-slate-400">Progress saves automatically</span>;
};

export const AppHeader = ({ email, saveState, onLogout }) => (
  <header className="sticky top-0 z-50 border-b border-slate-200/60 bg-white/85 backdrop-blur-md">
    <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3 md:px-8">
      <Logo />
      <div className="flex items-center gap-3 md:gap-5">
        <SaveIndicator state={saveState} />
        <span data-testid="header-user-email" className="hidden text-sm text-slate-500 md:inline">{email}</span>
        <Button data-testid="logout-button" variant="outline" size="sm" onClick={onLogout} className="rounded-full border-slate-300 font-semibold">
          Sign out
        </Button>
      </div>
    </div>
  </header>
);
