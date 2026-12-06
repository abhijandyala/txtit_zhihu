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
      <DialogContent className="max-w-2xl" data-testid="add-conversation-dialog">
        <DialogHeader>
          <DialogTitle>{t("playbook.add.title")}</DialogTitle>
          <DialogDescription>{t("playbook.add.desc")}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap gap-2">
          <span className="text-xs text-slate-500">{t("playbook.add.trySample")}</span>
          {SAMPLE_CALLS.map((s) => (
            <button
              key={s.label}
              type="button"
              data-testid={`sample-${s.country.toLowerCase()}`}
              onClick={() => setForm({ ...EMPTY, ...s, label: undefined, labelKey: undefined })}
              className="rounded-full border border-slate-200 px-2.5 py-0.5 text-xs text-slate-700 hover:bg-slate-50"
            >
              {t(s.labelKey)}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1">
              <Label htmlFor="c-contact">{t("playbook.brief.contact")}</Label>
              <Input id="c-contact" value={form.contact} onChange={set("contact")} placeholder="Hiroshi Sato" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="c-company">{t("playbook.brief.company")}</Label>
              <Input id="c-company" value={form.company} onChange={set("company")} placeholder="Kyoto Light Works" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="c-country">{t("playbook.brief.country")}</Label>
              <Input id="c-country" value={form.country} onChange={set("country")} placeholder="Japan" />
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="c-text">{t("playbook.add.transcript")}</Label>
            <Textarea id="c-text" required minLength={20} rows={9} value={form.text} onChange={set("text")} className="font-mono text-xs" />
          </div>
          <div className="grid grid-cols-[1fr_auto] gap-3">
            <div className="space-y-1">
              <Label htmlFor="c-outcome">{t("playbook.add.outcome")}</Label>
              <Input id="c-outcome" value={form.outcome} onChange={set("outcome")} placeholder={t("playbook.add.outcomePlaceholder")} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="c-channel">{t("playbook.add.type")}</Label>
              <select id="c-channel" value={form.channel} onChange={set("channel")} className="h-9 rounded-md border border-input bg-white px-2 text-sm">
                <option value="call">{t("playbook.channel.call")}</option>
                <option value="email">{t("playbook.channel.email")}</option>
              </select>
            </div>
          </div>
          <DialogFooter>
            <Button type="submit" disabled={busy} data-testid="learn-submit" className="bg-slate-900 text-white hover:bg-slate-800">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {busy ? t("playbook.add.learning") : t("playbook.add.learn")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
