import { useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { api, errMsg } from "../../lib/api";
import { KIND, SCOPE_LABEL } from "./theme";

// "Brief me": what the playbook knows before contacting someone, new or known.
export default function BriefDialog({ open, onOpenChange, contacts, onBriefed }) {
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
          <DialogTitle>Brief me · 通话前简报</DialogTitle>
          <DialogDescription>Before you contact someone: the lessons that apply to them, closest first.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1">
              <Label htmlFor="b-contact">Contact</Label>
              <Input id="b-contact" required list="known-contacts" value={form.contact} onChange={set("contact")} placeholder="Yuki Mori" />
              <datalist id="known-contacts">
                {contacts.map((c) => (
                  <option key={c.id} value={c.title} />
                ))}
              </datalist>
            </div>
            <div className="space-y-1">
              <Label htmlFor="b-company">Company</Label>
              <Input id="b-company" disabled={!!known} value={known ? "(known contact)" : form.company} onChange={set("company")} placeholder="Sapporo Light Co." />
            </div>
            <div className="space-y-1">
              <Label htmlFor="b-country">Country</Label>
              <Input id="b-country" disabled={!!known} value={known ? "" : form.country} onChange={set("country")} placeholder="Japan" />
            </div>
          </div>
          <div className="flex gap-3">
            <Input value={form.goal} onChange={set("goal")} placeholder="Goal of the call, e.g. introduce our LED panels and get a sample request" />
            <Button type="submit" disabled={busy} data-testid="brief-submit" className="bg-slate-900 text-white hover:bg-slate-800">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Brief me
            </Button>
          </div>
        </form>

        {brief && (
          <div className="max-h-80 space-y-3 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-4" data-testid="briefing-result">
            <p className="text-sm font-medium text-slate-900">
              {brief.contact.name}
              {brief.company && ` · ${brief.company}`}
              {brief.country && ` · ${brief.country}`}
              <span className="ml-2 font-normal text-slate-500">{brief.lessons.length} lessons, glowing in the web</span>
            </p>
            {brief.lessons.length === 0 && <p className="text-sm text-slate-500">{brief.text}</p>}
            {brief.lessons.map((l) => (
              <div key={l.id} className="flex items-start gap-2 text-sm">
                <span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: KIND[l.type].color }} />
                <div>
                  <p className="text-slate-800">{l.text}</p>
                  <p className="text-xs text-slate-500">
                    {KIND[l.type].label} · {SCOPE_LABEL[l.scope]}
                    {l.strength > 1 && ` · confirmed by ${l.strength} sources`}
                    {l.source === "zhihu" && " · from Zhihu"}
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
