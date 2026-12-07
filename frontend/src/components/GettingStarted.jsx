import { Link } from "react-router-dom";
import { Check, Compass, Mail, Settings as SettingsIcon } from "lucide-react";
import { useT } from "../i18n";

// A new real account: three steps to the first useful result, each ticked off as it's done.
// Booked's step bar: the current step has an ink outline and the one vermilion button; done steps get a check; later ones are quiet.
export default function GettingStarted({ setup }) {
  const { t } = useT();
  const steps = [
    { done: setup.profile, icon: SettingsIcon, to: "/settings", title: "start.1.title", body: "start.1.body", cta: "start.1.cta" },
    { done: setup.contacts > 0, icon: Compass, to: "/discover", title: "start.2.title", body: "start.2.body", cta: "start.2.cta" },
    { done: setup.emails > 0 || setup.calls > 0, icon: Mail, to: "/contacts", title: "start.3.title", body: "start.3.body", cta: "start.3.cta" },
  ];
  const next = steps.findIndex((s) => !s.done);
  return (
    <section className="rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="getting-started">
      <h2 className="text-2xl font-medium tracking-[-0.02em] text-ink">{t("start.title")}</h2>
      <ol className="mt-5 space-y-3">
        {steps.map((s, i) => {
          const current = i === next;
          return (
            <li key={s.title}
              className={`flex flex-col gap-4 rounded-lg border p-4 sm:flex-row sm:items-center sm:px-5 ${current ? "border-ink" : "border-hairline"}`}>
              <div className="flex min-w-0 flex-1 items-start gap-3">
                <span
                  className={`mt-px grid h-6 w-6 shrink-0 place-items-center rounded-full text-[13px] tabular-nums ${
                    s.done ? "bg-fill text-ink" : current ? "bg-ink text-white" : "border border-hairline text-body"
                  }`}
                >
                  {s.done ? <Check className="h-3.5 w-3.5" strokeWidth={2.25} /> : i + 1}
                </span>
                <div className="min-w-0">
                  <p className={`text-[15px] ${s.done ? "text-body line-through decoration-slate-300" : "text-ink"}`}>{t(s.title)}</p>
                  <p className="mt-0.5 text-sm leading-relaxed text-body">{t(s.body)}</p>
                </div>
              </div>
              {!s.done && (
                <Link
                  to={s.to}
                  className={`inline-flex h-9 shrink-0 items-center justify-center gap-1.5 self-start whitespace-nowrap rounded-lg px-3.5 text-sm transition-colors sm:self-auto ${
                    current
                      ? "bg-seal text-white hover:bg-seal-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2"
                      : "border border-hairline bg-white text-ink hover:bg-paper"
                  }`}
                  data-testid={`start-${i + 1}`}
                >
                  <s.icon className="h-4 w-4" strokeWidth={1.75} /> {t(s.cta)}
                </Link>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
