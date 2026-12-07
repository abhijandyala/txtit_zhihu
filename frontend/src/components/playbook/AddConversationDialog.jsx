import { useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { Textarea } from "../ui/textarea";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { SAMPLE_CALLS } from "./samples";
import { UI } from "./theme";
import "../landing/landing.css";

const EMPTY = { text: "", contact: "", company: "", country: "", outcome: "", channel: "call" };

// Paste a call or email; the playbook writes lessons from it and merges them into the web.
export default function AddConversationDialog({ open, onOpenChange, onLearned }) {
  const { t, lang } = useT();
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const { data } = await api.post("/playbook/interactions", form);
      const parts = [
        data.created.length && t("playbook.add.parts.new", { n: data.created.length }),
        data.strengthened.length && t("playbook.add.parts.strengthened", { n: data.strengthened.length }),
        data.weakened.length && t("playbook.add.parts.weakened", { n: data.weakened.length }),
      ].filter(Boolean);
      const joined = parts.join(lang === "zh" ? "，" : ", ") || t("playbook.add.nothing");
      toast.success(t(form.channel === "email" ? "playbook.add.learnedEmail" : "playbook.add.learnedCall", { parts: joined }), {
        description: t("playbook.add.moodLine", { mood: data.mood ? t(`playbook.mood.${data.mood}`) : "", summary: data.summary }),
      });
      onLearned(data);
      setForm(EMPTY);
      onOpenChange(false);
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(o) => !busy && onOpenChange(o)}>
      <DialogContent className={`max-w-2xl ${UI.dialog}`} data-testid="add-conversation-dialog">
        <DialogHeader className={UI.dialogHeader}>
          <DialogTitle className={UI.dialogTitle}>{t("playbook.add.title")}</DialogTitle>
          <DialogDescription className={UI.dialogDesc}>{t("playbook.add.desc")}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-[13px] text-body">{t("playbook.add.trySample")}</span>
          {SAMPLE_CALLS.map((s) => (
            <button
              key={s.label}
              type="button"
              data-testid={`sample-${s.country.toLowerCase()}`}
              onClick={() => setForm({ ...EMPTY, ...s, label: undefined, labelKey: undefined })}
              className="rounded-md border border-hairline bg-white px-2.5 py-1 text-[13px] text-ink transition-colors hover:bg-fill"
            >
              {t(s.labelKey)}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="c-contact" className={UI.label}>{t("playbook.brief.contact")}</Label>
              <Input id="c-contact" value={form.contact} onChange={set("contact")} placeholder="Hiroshi Sato" className={UI.input} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="c-company" className={UI.label}>{t("playbook.brief.company")}</Label>
              <Input id="c-company" value={form.company} onChange={set("company")} placeholder="Kyoto Light Works" className={UI.input} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="c-country" className={UI.label}>{t("playbook.brief.country")}</Label>
              <Input id="c-country" value={form.country} onChange={set("country")} placeholder="Japan" className={UI.input} />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="c-text" className={UI.label}>{t("playbook.add.transcript")}</Label>
            <Textarea id="c-text" required minLength={20} rows={9} value={form.text} onChange={set("text")} className="lp-mono rounded-lg border-hairline bg-white text-[12px] leading-relaxed shadow-none focus-visible:border-ink focus-visible:ring-0 md:text-[12px]" />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_auto]">
            <div className="space-y-1.5">
              <Label htmlFor="c-outcome" className={UI.label}>{t("playbook.add.outcome")}</Label>
              <Input id="c-outcome" value={form.outcome} onChange={set("outcome")} placeholder={t("playbook.add.outcomePlaceholder")} className={UI.input} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="c-channel" className={UI.label}>{t("playbook.add.type")}</Label>
              <select id="c-channel" value={form.channel} onChange={set("channel")} className="h-10 w-full rounded-lg border border-hairline bg-white px-2.5 text-[14px] text-ink outline-none focus-visible:border-ink sm:w-auto">
                <option value="call">{t("playbook.channel.call")}</option>
                <option value="email">{t("playbook.channel.email")}</option>
              </select>
            </div>
          </div>
          <DialogFooter className="pt-1">
            <Button type="submit" disabled={busy} data-testid="learn-submit" className={`${UI.primary} h-10 sm:h-10`}>
              {busy && <Loader2 className="h-4 w-4 animate-spin" />}
              {busy ? t("playbook.add.learning") : t("playbook.add.learn")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
