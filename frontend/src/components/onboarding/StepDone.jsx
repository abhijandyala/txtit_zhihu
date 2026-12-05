import { PartyPopper, Pencil, Mail, MailWarning } from "lucide-react";
import { PlanStatus } from "./StepPlan";
import { GhostButton } from "./Shell";

const Row = ({ label, value, testId }) => (
  <div className="flex flex-col gap-0.5 border-b border-slate-100 py-3 last:border-0 sm:flex-row sm:items-center sm:justify-between">
    <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</dt>
    <dd data-testid={testId} className="min-w-0 break-words text-sm font-medium text-slate-800 sm:text-right">{value}</dd>
  </div>
);

const EmailNote = ({ welcome, email }) => {
  if (welcome.status === "sent")
    return <p data-testid="welcome-email-status" className="flex items-center gap-2 text-sm text-slate-600"><Mail className="h-4 w-4 text-teal-700" /> We sent a welcome email to {email}.</p>;
  if (welcome.status === "failed")
    return <p data-testid="welcome-email-status" className="flex items-center gap-2 text-sm text-slate-600"><MailWarning className="h-4 w-4 text-amber-600" /> We couldn't send the welcome email, but your setup is saved.</p>;
  return <p data-testid="welcome-email-status" className="flex items-center gap-2 text-sm text-slate-500"><Mail className="h-4 w-4" /> Sending your welcome email...</p>;
};

const NEXT = (name) => [
  { title: `${name} studies your website and files`, tag: "Coming next", tone: "teal" },
  { title: "Practice calls in the simulator", tag: "Coming soon", tone: "amber" },
  { title: "Driving test, then Go Live", tag: "Coming soon", tone: "amber" },
];

export const StepDone = ({ state, onEdit }) => {
  const { business: b, files, contacts, voices, user } = state;
  const voice = voices.find((v) => v.id === b.voice_preset_id);
  return (
    <div data-testid="onboarding-complete" className="space-y-6">
      <section className="rise grain relative overflow-hidden rounded-2xl bg-slate-900 p-6 text-white sm:p-10">
        <PartyPopper className="h-7 w-7 text-teal-300" />
        <span data-testid="coming-next-label" className="mt-5 inline-flex rounded-full border border-teal-300/40 bg-teal-400/10 px-3 py-1 text-xs font-semibold text-teal-200">Coming next</span>
        <h1 data-testid="complete-headline" className="mt-3 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
          You're all set. Next, {b.assistant_name} will study your website and files.
        </h1>
        <p className="mt-3 max-w-xl text-sm text-slate-300 sm:text-base">Nothing calls your customers yet. We'll let you know when the next step is ready.</p>
      </section>
      <div className="grid gap-6 md:grid-cols-[1.3fr_1fr]">
        <section data-testid="onboarding-summary" className="rise rise-2 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900 md:text-lg">What we saved</h2>
            <GhostButton onClick={onEdit} data-testid="edit-setup-button" className="!w-auto"><Pencil className="mr-1.5 h-4 w-4" />Edit</GhostButton>
          </div>
          <dl className="mt-2">
            <Row label="Business" value={b.business_name} testId="summary-business-name" />
            <Row label="Owner" value={b.owner_name} testId="summary-owner-name" />
            <Row label="Cell phone" value={b.cell_phone} testId="summary-phone" />
            <Row label="Website" value={b.website} testId="summary-website" />
            <Row label="Files" value={`${files.length} uploaded`} testId="summary-files-count" />
            <Row label="Customers" value={`${contacts.count} contacts`} testId="summary-contacts-count" />
            <Row label="Assistant" value={`${b.assistant_name} · ${voice?.label || ""}`} testId="summary-assistant" />
            <Row label="Plan" value={<PlanStatus plan={b.plan} />} testId="summary-plan" />
          </dl>
          <div className="mt-4 border-t border-slate-100 pt-4"><EmailNote welcome={b.welcome_email} email={user.email} /></div>
        </section>
        <section className="rise rise-3 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
          <h2 className="text-base font-semibold text-slate-900 md:text-lg">What happens next</h2>
          <ol className="mt-4 space-y-3">
            {NEXT(b.assistant_name).map((n, i) => (
              <li key={n.title} data-testid={`next-item-${i + 1}`} className="flex items-start justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                <span className="text-sm font-medium text-slate-800">{n.title}</span>
                <span className={`shrink-0 rounded-full border px-2.5 py-0.5 text-xs font-medium ${n.tone === "teal" ? "border-teal-200 bg-teal-50 text-teal-800" : "border-amber-200 bg-amber-50 text-amber-700"}`}>{n.tag}</span>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
};
