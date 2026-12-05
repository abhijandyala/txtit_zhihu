import { useEffect, useState } from "react";
import { Loader2, Save, Send } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Textarea } from "../ui/textarea";
import { api, errMsg } from "../../lib/api";

// An unsent email: edit it in their language, read the translation, approve & send.
export default function DraftEditor({ message, status, onChanged }) {
  const [subject, setSubject] = useState(message.subject);
  const [body, setBody] = useState(message.body);
  const [tab, setTab] = useState("en");
  const [busy, setBusy] = useState(null);
  const dirty = subject !== message.subject || body !== message.body;

  useEffect(() => {
    setSubject(message.subject);
    setBody(message.body);
  }, [message.id, message.subject, message.body]);

  const save = async () => {
    setBusy("save");
    try {
      await api.put(`/outreach/messages/${message.id}`, { subject, body });
      toast.success("Draft saved");
      onChanged();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const send = async () => {
    setBusy("send");
    try {
      if (dirty) await api.put(`/outreach/messages/${message.id}`, { subject, body });
      const { data } = await api.post(`/outreach/messages/${message.id}/send`);
      toast.success(
        data.dry_run
          ? "Dry run: recorded as sent, nothing was delivered"
          : data.test_mode
            ? "Sent to your test inbox (test mode)"
            : `Sent to ${data.real_to_email}`,
      );
      onChanged();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const isReply = !!message.in_reply_to;
  const isInvite = message.kind === "invite";
  return (
    <div className="rounded-xl border-2 border-dashed border-teal-300 bg-teal-50/40 p-4" data-testid="draft-editor">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-wide text-teal-800">
          {isInvite ? "Calendar invite (draft)" : isReply ? "Suggested reply (draft)" : "First email (draft)"} · {message.language}
        </span>
        <ModeBadge status={status} to={message.real_to_email} />
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        <div className="space-y-2">
          <Input value={subject} onChange={(e) => setSubject(e.target.value)} disabled={isInvite} data-testid="draft-subject" />
          <Textarea rows={12} value={body} onChange={(e) => setBody(e.target.value)} disabled={isInvite} className="text-sm" data-testid="draft-body" />
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-3">
          <div className="mb-2 flex gap-1 text-xs">
            {[
              ["en", "English"],
              ["zh", "中文"],
            ].map(([k, label]) => (
              <button key={k} onClick={() => setTab(k)} className={`rounded px-2 py-0.5 ${tab === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
                {label}
              </button>
            ))}
            <span className="ml-auto text-slate-400">translation of the AI draft</span>
          </div>
          {tab === "en" && message.subject_en && <p className="mb-1 text-sm font-medium text-slate-800">{message.subject_en}</p>}
          {tab === "zh" && message.subject_zh && <p className="mb-1 text-sm font-medium text-slate-800">{message.subject_zh}</p>}
          <p className="whitespace-pre-wrap text-sm text-slate-600" data-testid={`translation-${tab}`}>
            {tab === "en" ? message.body_en : message.body_zh}
          </p>
        </div>
      </div>
      {message.error && <p className="mt-2 text-sm text-red-600">Last attempt failed: {message.error}</p>}
      <div className="mt-3 flex items-center gap-2">
        {!isInvite && (
          <Button variant="outline" size="sm" disabled={!dirty || !!busy} onClick={save}>
            {busy === "save" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Save className="mr-1.5 h-3.5 w-3.5" />} Save edits
          </Button>
        )}
        <Button size="sm" disabled={!!busy || !message.real_to_email} onClick={send} className="bg-slate-900 text-white hover:bg-slate-800" data-testid="approve-send">
          {busy === "send" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Send className="mr-1.5 h-3.5 w-3.5" />} Approve & send
        </Button>
        {!message.real_to_email && <span className="text-xs text-red-600">No email address for this contact</span>}
      </div>
    </div>
  );
}

export function ModeBadge({ status, to }) {
  if (!status) return null;
  if (status.dry_run)
    return <span className="rounded-full bg-violet-100 px-2 py-0.5 text-xs font-medium text-violet-800">Dry run: nothing is delivered</span>;
  if (status.test_mode)
    return (
      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800" data-testid="test-mode-badge">
        Test mode: goes to your inbox{to ? `, not ${to}` : ""}
        {!status.test_inbox_set && " (test inbox not set)"}
      </span>
    );
  return <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">Live: goes to {to}</span>;
}
