import { useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { KIND } from "./theme";

// "Brief me": what the playbook knows before contacting someone, new or known.
export default function BriefDialog({ open, onOpenChange, contacts, onBriefed }) {
  const { t, pick, country } = useT();
  const [form, setForm] = useState({ contact: "", company: "", country: "", goal: "" });
  const [busy, setBusy] = useState(false);
  const [brief, setBrief] = useState(null);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const known = contacts.find((c) => c.title.toLowerCase() === form.contact.trim().toLowerCase());

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const params = known
        ? { contact_id: known.id, goal: form.goal }
        : { contact: form.contact, company: form.company, country: form.country, goal: form.goal };
      const { data } = await api.get("/playbook/briefing", { params });
      setBrief(data);
      onBriefed(data);
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  const close = (o) => {
    if (!o) setBrief(null);
    onOpenChange(o);
  };

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="max-w-2xl" data-testid="brief-dialog">
        <DialogHeader>
          <DialogTitle>{t("playbook.brief.title")}</DialogTitle>
          <DialogDescription>{t("playbook.brief.desc")}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1">
              <Label htmlFor="b-contact">{t("playbook.brief.contact")}</Label>
              <Input id="b-contact" required list="known-contacts" value={form.contact} onChange={set("contact")} placeholder="Yuki Mori" />
              <datalist id="known-contacts">
                {contacts.map((c) => (
                  <option key={c.id} value={c.title} />
                ))}
              </datalist>
            </div>
            <div className="space-y-1">
              <Label htmlFor="b-company">{t("playbook.brief.company")}</Label>
              <Input id="b-company" disabled={!!known} value={known ? t("playbook.brief.knownContact") : form.company} onChange={set("company")} placeholder="Sapporo Light Co." />
            </div>
            <div className="space-y-1">
              <Label htmlFor="b-country">{t("playbook.brief.country")}</Label>
              <Input id="b-country" disabled={!!known} value={known ? "" : form.country} onChange={set("country")} placeholder="Japan" />
            </div>
          </div>
          <div className="flex gap-3">
            <Input value={form.goal} onChange={set("goal")} placeholder={t("playbook.brief.goal")} />
            <Button type="submit" disabled={busy} data-testid="brief-submit" className="bg-slate-900 text-white hover:bg-slate-800">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} {t("playbook.briefMe")}
            </Button>
          </div>
        </form>

        {brief && (
          <div className="max-h-80 space-y-3 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-4" data-testid="briefing-result">
            <p className="text-sm font-medium text-slate-900">
              {brief.contact.name}
              {brief.company && ` · ${brief.company}`}
              {brief.country && ` · ${country(brief.country)}`}
              <span className="ml-2 font-normal text-slate-500">{t("playbook.brief.lessons", { n: brief.lessons.length })}</span>
            </p>
            {brief.lessons.length === 0 && <p className="text-sm text-slate-500">{brief.text}</p>}
            {brief.lessons.map((l) => (
              <div key={l.id} className="flex items-start gap-2 text-sm">
                <span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: KIND[l.type].color }} />
                <div>
                  <p className="text-slate-800">{pick(l.text, l.zh)}</p>
                  <p className="text-xs text-slate-500">
                    {t(`playbook.kind.${l.type}`)} · {t(`playbook.scope.${l.scope}`)}
                    {l.strength > 1 && ` · ${t("playbook.brief.confirmedBy", { n: l.strength })}`}
                    {l.source === "zhihu" && ` · ${t("playbook.brief.fromZhihu")}`}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
