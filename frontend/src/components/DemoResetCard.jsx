import { useEffect, useState } from "react";
import { Loader2, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useT } from "../i18n";
import { startTour } from "./Tour";
import { useStrings } from "./landing/shared";

// Demo accounts only: put the saved demo story back (countries, contacts, emails, calls, lessons).
export default function DemoResetCard() {
  const { user } = useAuth();
  const { t } = useT();
  // one line instead of settings.demo.body (no longer shown); keeps the 24-hour deletion fact
  const s = useStrings({
    en: { body: "Your own demo, deleted after 24 hours. Reset restores the original story." },
    zh: { body: "专属演示账号，24 小时后删除。重置可恢复最初的演示内容。" },
  });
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
    <section className="mt-6 rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="demo-reset">
      <h2 className="text-[20px] font-medium leading-snug tracking-[-0.015em] text-ink">{t("settings.demo.title")}</h2>
      <p className="mt-1 max-w-2xl text-[14px] leading-relaxed text-body">{s.body}</p>
      {limits?.limited && (
        <div className="mt-6" data-testid="demo-limits">
          <p className="mb-3 text-[14px] font-medium text-ink">{t("settings.demo.limitsTitle")}</p>
          <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {Object.entries(limits.limits).map(([k, v]) => {
              const left = k === "browser_seconds" ? Math.max(0, Math.floor((v.limit - v.used) / 60)) : Math.max(0, v.limit - v.used);
              const limit = k === "browser_seconds" ? v.limit / 60 : v.limit;
              const pct = limit ? Math.min(100, Math.round((left / limit) * 100)) : 0;
              return (
                <li key={k} className="flex min-w-0 flex-col rounded-panel border border-hairline p-4">
                  <p className="text-[28px] font-normal leading-none tracking-[-0.03em] tabular-nums text-ink">{left}</p>
                  <p className="mt-2 flex-1 text-[13px] leading-snug text-body">{t(`settings.demo.limit.${k}`, { left, limit })}</p>
                  <div className="mt-3 h-[3px] overflow-hidden rounded-full bg-hairline" aria-hidden="true">
                    <div className="h-full rounded-full bg-ink" style={{ width: `${pct}%` }} />
                  </div>
                </li>
              );
            })}
          </ul>
          <p className="mt-3 text-[13px] text-body">{t("settings.demo.safe")}</p>
        </div>
      )}
      <div className="mt-6 flex flex-wrap gap-2 border-t border-hairline pt-6">
        <Button
          variant="outline"
          disabled={busy}
          onClick={reset}
          data-testid="demo-reset-button"
          className="h-10 rounded-lg border-hairline bg-white px-4 text-[14px] font-normal text-ink shadow-none hover:bg-fill hover:text-ink"
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RotateCcw className="h-4 w-4" strokeWidth={1.75} />} {t("settings.demo.button")}
        </Button>
        <Button
          variant="ghost"
          onClick={startTour}
          data-testid="tour-again"
          className="h-10 rounded-lg px-4 text-[14px] font-normal text-body hover:bg-fill hover:text-ink"
        >
          {t("settings.demo.tour")}
        </Button>
      </div>
    </section>
  );
}
