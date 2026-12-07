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
    <section className="mt-6 rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="briefing-email">
      <div className="flex items-start gap-4">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg border border-hairline" aria-hidden="true">
          <Mail className="h-4 w-4 text-body" strokeWidth={1.75} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-[20px] font-medium leading-snug tracking-[-0.015em] text-ink">
            {t("settings.be.title")}
          </h2>
          <p className="mt-1 text-[14px] leading-relaxed text-body">
            {t("settings.be.desc", { time: st.work_start, tz: st.timezone })}
          </p>
        </div>
        <Switch
          checked={st.enabled}
          disabled={!!busy}
          onCheckedChange={(v) => patch({ daily_briefing: v }, v ? t("settings.be.on") : t("settings.be.off"))}
          className="mt-1 shadow-none focus-visible:ring-ink data-[state=checked]:bg-ink data-[state=unchecked]:bg-[#D4D7DC]"
          data-testid="briefing-switch"
        />
      </div>

      <div className="mt-6 grid gap-6 border-t border-hairline pt-6 sm:grid-cols-2 sm:gap-8 [&>*]:min-w-0">
        <div className="space-y-2">
          <label htmlFor="owner-email" className="block text-[13px] font-medium leading-none text-ink">{t("settings.be.yourEmail")}</label>
          <div className="flex gap-2">
            <Input
              id="owner-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@yourcompany.com"
              className="h-10 min-w-0 rounded-lg border-hairline bg-white text-[15px] text-ink shadow-none placeholder:text-body/50 focus-visible:border-ink focus-visible:ring-0 md:text-[15px]"
              data-testid="owner-email"
            />
            <Button
              variant="outline"
              disabled={!!busy || email === (ownerEmail || "")}
              onClick={() => patch({ owner_email: email.trim() }, t("settings.be.emailSaved"))}
              className="h-10 shrink-0 rounded-lg border-hairline bg-white px-4 text-[14px] font-normal text-ink shadow-none hover:bg-fill hover:text-ink"
            >
              {t("settings.be.save")}
            </Button>
          </div>
          <p className="text-[12px] leading-snug text-body">
            {st.test_mode ? (
              <>{t("settings.be.testMode", { to: st.to ? ` (${st.to})` : t("settings.be.testNotSet") })}</>
            ) : (
              <>{t("settings.be.goesHere")}</>
            )}
            {st.dry_run && t("settings.be.dryNote")}
          </p>
        </div>
        <div className="text-[14px]">
          <p className="flex flex-wrap justify-between gap-x-4 gap-y-0.5 border-b border-hairline pb-2.5">
            <span className="text-body">{t("settings.be.lastSent")}</span>
            <span className="text-ink sm:text-right">
              {st.last ? `${at(st.last.sent_at, st.timezone, lang)} (${st.last.how === "quiet" ? t("settings.be.skippedQuiet") : t(`settings.be.how.${st.last.how}`)}${st.last.dry_run ? t("settings.be.dryRunShort") : ""})` : t("settings.be.never")}
            </span>
          </p>
          <p className="flex flex-wrap justify-between gap-x-4 gap-y-0.5 border-b border-hairline py-2.5" data-testid="briefing-next">
            <span className="text-body">{t("settings.be.next")}</span>
            <span className="text-ink sm:text-right">{st.enabled ? at(st.next, st.timezone, lang) : t("settings.be.nextOff")}</span>
          </p>
          <Button
            variant="outline"
            className="mt-4 h-10 rounded-lg border-hairline bg-white px-4 text-[14px] font-normal text-ink shadow-none hover:bg-fill hover:text-ink"
            disabled={!!busy || !st.to}
            onClick={sendNow}
            data-testid="briefing-send-now"
          >
            {busy === "send" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" strokeWidth={1.75} />} {t("settings.be.sendNow")}
          </Button>
        </div>
      </div>
    </section>
  );
}
