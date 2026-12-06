import { useEffect, useState } from "react";
import { Loader2, Save, Send } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Textarea } from "../ui/textarea";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";

// An unsent email: edit it in their language, read the translation, approve & send.
export default function DraftEditor({ message, status, onChanged }) {
  const { t, lang, language } = useT();
  const [subject, setSubject] = useState(message.subject);
  const [body, setBody] = useState(message.body);
  const [tab, setTab] = useState(lang);
  const [busy, setBusy] = useState(null);
  const dirty = subject !== message.subject || body !== message.body;
  // "[confirm …]" parts the AI left for you to fill in: sending waits until they're gone
  const placeholders = [...`${subject}\n${body}`.matchAll(/\[confirm[^\]]*\]/gi)].map((m) => m[0]);

  useEffect(() => {
    setSubject(message.subject);
    setBody(message.body);
  }, [message.id, message.subject, message.body]);

  const save = async () => {
    setBusy("save");
    try {
      await api.put(`/outreach/messages/${message.id}`, { subject, body });
      toast.success(t("contacts.draft.saved"));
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
          ? t("contacts.draft.dryRunSent")
          : data.test_mode
            ? t("contacts.draft.testSent")
            : t("contacts.draft.sentTo", { email: data.real_to_email }),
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
          {isInvite ? t("contacts.draft.invite") : isReply ? t("contacts.draft.reply") : t("contacts.draft.first")} · {language(message.language)}
        </span>
        <ModeBadge status={status} to={message.real_to_email} />
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        <div className="space-y-2">
          <Input value={subject} onChange={(e) => setSubject(e.target.value)} disabled={isInvite} data-testid="draft-subject" />
          <Textarea rows={12} value={body} onChange={(e) => setBody(e.target.value)} disabled={isInvite} className={`text-sm ${placeholders.length ? "border-amber-400 ring-1 ring-amber-300" : ""}`} data-testid="draft-body" />
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-3">
          <div className="mb-2 flex gap-1 text-xs">
            {[
              ["en", t("common.english")],
              ["zh", t("common.chinese")],
            ].map(([k, label]) => (
              <button key={k} onClick={() => setTab(k)} className={`rounded px-2 py-0.5 ${tab === k ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
                {label}
              </button>
            ))}
            <span className="ml-auto text-slate-400">{t("contacts.draft.translation")}</span>
          </div>
          {tab === "en" && message.subject_en && <p className="mb-1 text-sm font-medium text-slate-800">{message.subject_en}</p>}
          {tab === "zh" && message.subject_zh && <p className="mb-1 text-sm font-medium text-slate-800">{message.subject_zh}</p>}
          <p className="whitespace-pre-wrap text-sm text-slate-600" data-testid={`translation-${tab}`}>
            {tab === "en" ? message.body_en : message.body_zh}
          </p>
        </div>
      </div>
      {placeholders.length > 0 && (
        <div className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-2 text-sm text-amber-900" data-testid="placeholders">
          <p className="font-medium">{t("contacts.placeholders.title", { n: placeholders.length })}</p>
          <div className="mt-1 flex flex-wrap gap-1">
            {placeholders.map((p, i) => (
              <code key={i} className="rounded bg-amber-100 px-1.5 py-0.5 text-xs">{p}</code>
            ))}
          </div>
        </div>
      )}
      {message.error && <p className="mt-2 text-sm text-red-600">{t("contacts.draft.failed", { error: message.error })}</p>}
      <div className="mt-3 flex items-center gap-2">
        {!isInvite && (
          <Button variant="outline" size="sm" disabled={!dirty || !!busy} onClick={save}>
            {busy === "save" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Save className="mr-1.5 h-3.5 w-3.5" />} {t("contacts.draft.save")}
          </Button>
        )}
        <Button size="sm" disabled={!!busy || !message.real_to_email || placeholders.length > 0} onClick={send} className="bg-slate-900 text-white hover:bg-slate-800" data-testid="approve-send">
          {busy === "send" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Send className="mr-1.5 h-3.5 w-3.5" />} {t("contacts.draft.send")}
        </Button>
        {!message.real_to_email && <span className="text-xs text-red-600">{t("contacts.draft.noEmail")}</span>}
      </div>
    </div>
  );
}

export function ModeBadge({ status, to }) {
  const { t, language } = useT();
  if (!status) return null;
  if (status.demo)
    return <span className="rounded-full bg-violet-100 px-2 py-0.5 text-xs font-medium text-violet-800" data-testid="demo-badge">{t("contacts.mode.demo")}</span>;
  if (status.dry_run)
    return <span className="rounded-full bg-violet-100 px-2 py-0.5 text-xs font-medium text-violet-800">{t("contacts.mode.dryRun")}</span>;
  if (status.test_mode)
    return (
      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800" data-testid="test-mode-badge">
        {to ? t("contacts.mode.testNot", { to }) : t("contacts.mode.test")}
        {!status.test_inbox_set && t("contacts.mode.testNotSet")}
      </span>
    );
  return <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-800">{t("contacts.mode.live", { to })}</span>;
}
