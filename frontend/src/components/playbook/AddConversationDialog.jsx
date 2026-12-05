import { useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { Textarea } from "../ui/textarea";
import { api, errMsg } from "../../lib/api";
import { SAMPLE_CALLS } from "./samples";

const EMPTY = { text: "", contact: "", company: "", country: "", outcome: "", channel: "call" };

// Paste a call or email; the playbook writes lessons from it and merges them into the web.
export default function AddConversationDialog({ open, onOpenChange, onLearned }) {
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const { data } = await api.post("/playbook/interactions", form);
      const parts = [
        data.created.length && `${data.created.length} new`,
        data.strengthened.length && `${data.strengthened.length} strengthened`,
        data.weakened.length && `${data.weakened.length} weakened`,
      ].filter(Boolean);
      toast.success(`Learned from this ${form.channel}: ${parts.join(", ") || "nothing new"}`, {
        description: `Mood: ${data.mood}. ${data.summary}`,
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
          <DialogTitle>Add a conversation · 添加对话</DialogTitle>
          <DialogDescription>Paste a call transcript or an email. The agent writes lessons from it and adds them to the playbook.</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap gap-2">
          <span className="text-xs text-slate-500">Try a sample:</span>
          {SAMPLE_CALLS.map((s) => (
            <button
              key={s.label}
              type="button"
              data-testid={`sample-${s.country.toLowerCase()}`}
              onClick={() => setForm({ ...EMPTY, ...s, label: undefined })}
              className="rounded-full border border-slate-200 px-2.5 py-0.5 text-xs text-slate-700 hover:bg-slate-50"
            >
              {s.label}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="space-y-3">
          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1">
              <Label htmlFor="c-contact">Contact</Label>
              <Input id="c-contact" value={form.contact} onChange={set("contact")} placeholder="Hiroshi Sato" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="c-company">Company</Label>
              <Input id="c-company" value={form.company} onChange={set("company")} placeholder="Kyoto Light Works" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="c-country">Country</Label>
              <Input id="c-country" value={form.country} onChange={set("country")} placeholder="Japan" />
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="c-text">Transcript or email</Label>
            <Textarea id="c-text" required minLength={20} rows={9} value={form.text} onChange={set("text")} className="font-mono text-xs" />
          </div>
          <div className="grid grid-cols-[1fr_auto] gap-3">
            <div className="space-y-1">
              <Label htmlFor="c-outcome">Outcome (optional)</Label>
              <Input id="c-outcome" value={form.outcome} onChange={set("outcome")} placeholder="Booked a demo for Thursday" />
            </div>
            <div className="space-y-1">
              <Label htmlFor="c-channel">Type</Label>
              <select id="c-channel" value={form.channel} onChange={set("channel")} className="h-9 rounded-md border border-input bg-white px-2 text-sm">
                <option value="call">Call</option>
                <option value="email">Email</option>
              </select>
            </div>
          </div>
          <DialogFooter>
            <Button type="submit" disabled={busy} data-testid="learn-submit" className="bg-slate-900 text-white hover:bg-slate-800">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {busy ? "Learning…" : "Learn from it"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
