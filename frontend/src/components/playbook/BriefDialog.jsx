import { useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import { UI, swatchStyle } from "./theme";
import "../landing/landing.css";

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
      <DialogContent className={`max-w-2xl ${UI.dialog}`} data-testid="brief-dialog">
        <DialogHeader className={UI.dialogHeader}>
          <DialogTitle className={UI.dialogTitle}>{t("playbook.brief.title")}</DialogTitle>
          <DialogDescription className={UI.dialogDesc}>{t("playbook.brief.desc")}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="b-contact" className={UI.label}>{t("playbook.brief.contact")}</Label>
              <Input id="b-contact" required list="known-contacts" value={form.contact} onChange={set("contact")} placeholder="Yuki Mori" className={UI.input} />
              <datalist id="known-contacts">
                {contacts.map((c) => (
                  <option key={c.id} value={c.title} />
                ))}
              </datalist>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="b-company" className={UI.label}>{t("playbook.brief.company")}</Label>
              <Input id="b-company" disabled={!!known} value={known ? t("playbook.brief.knownContact") : form.company} onChange={set("company")} placeholder="Sapporo Light Co." className={UI.input} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="b-country" className={UI.label}>{t("playbook.brief.country")}</Label>
              <Input id="b-country" disabled={!!known} value={known ? "" : form.country} onChange={set("country")} placeholder="Japan" className={UI.input} />
            </div>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input value={form.goal} onChange={set("goal")} placeholder={t("playbook.brief.goal")} className={UI.input} />
            <Button type="submit" disabled={busy} data-testid="brief-submit" className={`${UI.primary} h-10 shrink-0 sm:h-10`}>
              {busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("playbook.briefMe")}
            </Button>
          </div>
        </form>

        {brief && (
          <div className="max-h-80 overflow-y-auto rounded-lg border border-hairline bg-white" data-testid="briefing-result">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 border-b border-hairline bg-paper px-5 py-3.5">
              <p className="text-[15px] font-medium text-ink">
                {brief.contact.name}
                {brief.company && <span className="font-normal text-body">{` · ${brief.company}`}</span>}
                {brief.country && <span className="font-normal text-body">{` · ${country(brief.country)}`}</span>}
              </p>
              <span className={UI.tag}>{t("playbook.brief.lessons", { n: brief.lessons.length })}</span>
            </div>
            {brief.lessons.length === 0 && <p className="px-5 py-4 text-[14px] text-body">{brief.text}</p>}
            <ul className="divide-y divide-hairline">
              {brief.lessons.map((l) => (
                <li key={l.id} className="flex items-start gap-3 px-5 py-3.5">
                  <span className="mt-[7px] h-2 w-2 shrink-0 rounded-full" style={swatchStyle(l.type)} />
                  <div className="min-w-0">
                    <p className="text-[14px] leading-relaxed text-ink">{pick(l.text, l.zh)}</p>
                    <p className="lp-mono mt-1 text-[11px] uppercase tracking-[0.06em] text-[rgb(140,147,156)]">
                      {t(`playbook.kind.${l.type}`)} · {t(`playbook.scope.${l.scope}`)}
                      {l.strength > 1 && ` · ${t("playbook.brief.confirmedBy", { n: l.strength })}`}
                      {l.source === "zhihu" && ` · ${t("playbook.brief.fromZhihu")}`}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
