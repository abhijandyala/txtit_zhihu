import { useCallback, useEffect, useState } from "react";
import { Loader2, Mail, Send } from "lucide-react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Switch } from "./ui/switch";
import { api, errMsg } from "../lib/api";
import { useT } from "../i18n";

const at = (iso, tz, lang) =>
  iso ? new Date(iso).toLocaleString(lang === "zh" ? "zh-CN" : "en-GB", { timeZone: tz, weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";

// Daily briefing email: on/off, where it goes, when it goes next, and "Send it now".
export default function BriefingEmailCard({ ownerEmail, onPatch }) {
  const { t, lang } = useT();
  const [st, setSt] = useState(null);
  const [email, setEmail] = useState(ownerEmail || "");
  const [busy, setBusy] = useState(null);

  const load = useCallback(() => api.get("/today/email").then(({ data }) => setSt(data)), []);
  useEffect(() => {
    load().catch((e) => toast.error(errMsg(e)));
  }, [load]);
  useEffect(() => setEmail(ownerEmail || ""), [ownerEmail]);

  const patch = async (p, msg) => {
    setBusy("save");
    try {
      await onPatch(p);
      await load();
      if (msg) toast.success(msg);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const sendNow = async () => {
    setBusy("send");
    try {
      const { data } = await api.post("/today/email/send");
      toast.success(data.dry_run ? t("settings.be.dryToast", { to: data.to }) : t("settings.be.sentToast", { to: data.to }));
      await load();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  if (!st) return null;
  return (
    <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6" data-testid="briefing-email">
      <div className="flex items-start gap-3">
        <Mail className="mt-0.5 h-5 w-5 text-teal-700" />
        <div className="flex-1">
          <h2 className="font-display text-lg font-semibold text-slate-900">
            {t("settings.be.title")}
          </h2>
          <p className="text-sm text-slate-600">
            {t("settings.be.desc", { time: st.work_start, tz: st.timezone })}
          </p>
        </div>
        <Switch checked={st.enabled} disabled={!!busy} onCheckedChange={(v) => patch({ daily_briefing: v }, v ? t("settings.be.on") : t("settings.be.off"))} data-testid="briefing-switch" />
      </div>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <label htmlFor="owner-email" className="text-sm font-medium text-slate-900">{t("settings.be.yourEmail")}</label>
          <div className="flex gap-2">
            <Input id="owner-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@yourcompany.com" data-testid="owner-email" />
            <Button variant="outline" disabled={!!busy || email === (ownerEmail || "")} onClick={() => patch({ owner_email: email.trim() }, t("settings.be.emailSaved"))}>
              {t("settings.be.save")}
            </Button>
          </div>
          <p className="text-xs text-slate-500">
            {st.test_mode ? (
              <>{t("settings.be.testMode", { to: st.to ? ` (${st.to})` : t("settings.be.testNotSet") })}</>
            ) : (
              <>{t("settings.be.goesHere")}</>
            )}
            {st.dry_run && t("settings.be.dryNote")}
          </p>
        </div>
        <div className="space-y-1 text-sm text-slate-600">
          <p>
            <span className="text-slate-400">{t("settings.be.lastSent")}</span>
            {st.last ? `${at(st.last.sent_at, st.timezone, lang)} (${st.last.how === "quiet" ? t("settings.be.skippedQuiet") : t(`settings.be.how.${st.last.how}`)}${st.last.dry_run ? t("settings.be.dryRunShort") : ""})` : t("settings.be.never")}
          </p>
          <p data-testid="briefing-next">
            <span className="text-slate-400">{t("settings.be.next")}</span>
            {st.enabled ? at(st.next, st.timezone, lang) : t("settings.be.nextOff")}
          </p>
          <Button size="sm" className="mt-2 bg-slate-900 text-white hover:bg-slate-800" disabled={!!busy || !st.to} onClick={sendNow} data-testid="briefing-send-now">
            {busy === "send" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Send className="mr-1.5 h-3.5 w-3.5" />} {t("settings.be.sendNow")}
          </Button>
        </div>
      </div>
    </section>
  );
}
