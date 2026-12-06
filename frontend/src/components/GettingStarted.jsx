import { Link } from "react-router-dom";
import { CheckCircle2, Circle, Compass, Mail, Settings as SettingsIcon } from "lucide-react";
import { useT } from "../i18n";

// A new real account: three steps to the first useful result, each ticked off as it's done.
export default function GettingStarted({ setup }) {
  const { t } = useT();
  const steps = [
    { done: setup.profile, icon: SettingsIcon, to: "/settings", title: "start.1.title", body: "start.1.body", cta: "start.1.cta" },
    { done: setup.contacts > 0, icon: Compass, to: "/discover", title: "start.2.title", body: "start.2.body", cta: "start.2.cta" },
    { done: setup.emails > 0 || setup.calls > 0, icon: Mail, to: "/contacts", title: "start.3.title", body: "start.3.body", cta: "start.3.cta" },
  ];
  const next = steps.findIndex((s) => !s.done);
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6" data-testid="getting-started">
      <h2 className="font-display text-lg font-semibold text-slate-900">{t("start.title")}</h2>
      <p className="mt-1 text-sm text-slate-600">{t("start.body")}</p>
      <ol className="mt-4 space-y-3">
        {steps.map((s, i) => (
          <li key={s.title} className={`flex items-start gap-3 rounded-xl border p-3 ${i === next ? "border-teal-300 bg-teal-50/50" : "border-slate-200"}`}>
            {s.done ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" /> : <Circle className="mt-0.5 h-5 w-5 shrink-0 text-slate-300" />}
            <div className="min-w-0 flex-1">
              <p className={`text-sm font-semibold ${s.done ? "text-slate-500 line-through" : "text-slate-900"}`}>{t(s.title)}</p>
              <p className="text-sm text-slate-600">{t(s.body)}</p>
            </div>
            {!s.done && (
              <Link to={s.to} className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium ${i === next ? "bg-slate-900 text-white hover:bg-slate-800" : "text-teal-700 hover:underline"}`} data-testid={`start-${i + 1}`}>
                <s.icon className="mr-1 inline h-3.5 w-3.5" /> {t(s.cta)}
              </Link>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
