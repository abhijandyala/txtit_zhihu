import { useEffect, useState } from "react";
import { Loader2, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useT } from "../i18n";
import { startTour } from "./Tour";

// Demo accounts only: put the saved demo story back (countries, contacts, emails, calls, lessons).
export default function DemoResetCard() {
  const { user } = useAuth();
  const { t } = useT();
  const [busy, setBusy] = useState(false);
  const [limits, setLimits] = useState(null);
  useEffect(() => {
    if (user?.is_demo) api.get("/demo/limits").then(({ data }) => setLimits(data)).catch(() => {});
  }, [user]);
  if (!user?.is_demo) return null;
  const reset = async () => {
    if (!window.confirm(t("settings.demo.confirm"))) return;
    setBusy(true);
    try {
      const { data } = await api.post("/demo/reset");
      toast.success(t("settings.demo.done", { ms: data.ms }));
      window.location.assign("/today");
    } catch (e) {
      toast.error(errMsg(e));
      setBusy(false);
    }
  };
  return (
    <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6" data-testid="demo-reset">
      <h2 className="font-display text-lg font-semibold text-slate-900">{t("settings.demo.title")}</h2>
      <p className="mt-1 text-sm text-slate-600">{t("settings.demo.body")}</p>
      {limits?.limited && (
        <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-700" data-testid="demo-limits">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">{t("settings.demo.limitsTitle")}</p>
          <ul className="grid gap-1 sm:grid-cols-2">
            {Object.entries(limits.limits).map(([k, v]) => (
              <li key={k}>
                {t(`settings.demo.limit.${k}`, {
                  left: k === "browser_seconds" ? Math.max(0, Math.floor((v.limit - v.used) / 60)) : Math.max(0, v.limit - v.used),
                  limit: k === "browser_seconds" ? v.limit / 60 : v.limit,
                })}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-slate-500">{t("settings.demo.safe")}</p>
        </div>
      )}
      <Button variant="outline" className="mt-3" disabled={busy} onClick={reset} data-testid="demo-reset-button">
        {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RotateCcw className="mr-2 h-4 w-4" />} {t("settings.demo.button")}
      </Button>
      <Button variant="ghost" className="ml-2 mt-3" onClick={startTour} data-testid="tour-again">
        {t("settings.demo.tour")}
      </Button>
    </section>
  );
}
