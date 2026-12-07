import { useEffect, useState } from "react";
import { Loader2, Save, Send } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Textarea } from "../ui/textarea";
import { api, errMsg } from "../../lib/api";
import { useT } from "../../i18n";
import "../landing/landing.css";

// Booked's buttons, at panel size: primary = vermilion (the one action to take), secondary = white with a hairline.
export const BTN_PRIMARY = "h-9 rounded-lg bg-seal px-4 text-[13px] font-medium text-white shadow-none hover:bg-seal-deep focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-1";
export const BTN_OUTLINE = "h-9 rounded-lg border border-hairline bg-white px-4 text-[13px] font-medium text-ink shadow-none hover:bg-canvas hover:text-ink";
// Quiet sentence-case meta line ("You sent · Sun 6 Dec, 14:19")
export const EYEBROW = "text-xs leading-4 text-[rgb(99,109,122)]";
const FIELD = "rounded-lg border-hairline bg-white shadow-none focus-visible:ring-1 focus-visible:ring-ink";

// A small segmented control (original language / EN / 中文).
export function Segmented({ options, value, onChange, className = "" }) {
  return (
    <span className={`inline-flex shrink-0 rounded-md bg-fill p-0.5 ${className}`}>
      {options.map(([k, label]) => (
        <button
          key={k}
          type="button"
          onClick={() => onChange(k)}
          aria-pressed={value === k}
          className={`whitespace-nowrap rounded-[5px] px-2 py-0.5 text-[11px] leading-4 transition-colors ${
            value === k ? "bg-white text-ink shadow-[0_0_0_1px_#E6E8EB]" : "text-body hover:text-ink"
          }`}
        >
          {label}
        </button>
      ))}
    </span>
  );
}

// An unsent email: edit it in their language, read the translation, approve & send.
export default function DraftEditor({ message, onChanged }) { // `status` is still passed; the mode notice lives in the contact header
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
  const meta = typeof message.classification === "string" ? safeJson(message.classification) : message.classification;
  const isFollowUp = !!meta?.follow_up_of_call;
  return (
    <section className="rounded-panel border border-hairline bg-white p-5 sm:p-6" data-testid="draft-editor">
      {/* where it goes (demo / test / live) is shown once, in the contact header */}
      <p className="mb-4 text-[15px] font-medium leading-snug text-ink">
        {isInvite ? t("contacts.draft.invite") : isReply ? t("contacts.draft.reply") : isFollowUp ? t("contacts.draft.followUp") : t("contacts.draft.first")}
        <span className="font-normal text-body"> · {language(message.language)}</span>
      </p>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="min-w-0 space-y-2">
          <Input value={subject} onChange={(e) => setSubject(e.target.value)} disabled={isInvite} className={`${FIELD} font-medium text-ink`} data-testid="draft-subject" />
          <Textarea
            rows={12}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            disabled={isInvite}
            className={`${FIELD} text-sm leading-relaxed text-ink ${placeholders.length ? "border-seal ring-1 ring-seal/25" : ""}`}
            data-testid="draft-body"
          />
        </div>
        <div className="min-w-0 rounded-lg border border-hairline bg-paper p-4">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Segmented
              value={tab}
              onChange={setTab}
              options={[
                ["en", t("common.english")],
                ["zh", t("common.chinese")],
              ]}
            />
          </div>
          {tab === "en" && message.subject_en && <p className="mb-2 text-sm font-medium text-ink">{message.subject_en}</p>}
          {tab === "zh" && message.subject_zh && <p className="mb-2 text-sm font-medium text-ink">{message.subject_zh}</p>}
          <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-body" data-testid={`translation-${tab}`}>
            {tab === "en" ? message.body_en : message.body_zh}
          </p>
        </div>
      </div>
      {placeholders.length > 0 && (
        <div className="mt-4 rounded-lg bg-seal-soft p-3 text-sm text-seal-deep" data-testid="placeholders">
          <div className="min-w-0">
            <p className="font-medium">{t("contacts.placeholders.title", { n: placeholders.length })}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {placeholders.map((p, i) => (
                <code key={i} className="lp-mono break-all rounded-md bg-white px-1.5 py-0.5 text-xs text-ink">
                  {p}
                </code>
              ))}
            </div>
          </div>
        </div>
      )}
      {message.error && <p className="mt-3 text-sm text-red-700">{t("contacts.draft.failed", { error: message.error })}</p>}
      <div className="mt-5 flex flex-wrap items-center gap-2">
        {!isInvite && (
          <Button variant="outline" disabled={!dirty || !!busy} onClick={save} className={BTN_OUTLINE}>
            {busy === "save" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5 text-body" strokeWidth={1.75} />} {t("contacts.draft.save")}
          </Button>
        )}
        <Button disabled={!!busy || !message.real_to_email || placeholders.length > 0} onClick={send} className={BTN_PRIMARY} data-testid="approve-send">
          {busy === "send" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" strokeWidth={1.75} />} {t("contacts.draft.send")}
        </Button>
        {!message.real_to_email && <span className="text-xs text-red-700">{t("contacts.draft.noEmail")}</span>}
      </div>
    </section>
  );
}

// Where an email will actually go, as one quiet line in the contact header. Only "live" (real delivery) gets colour.
export function ModeBadge({ status, to }) {
  const { t } = useT();
  if (!status) return null;
  const chip = "inline-flex max-w-full items-center text-xs leading-4";
  if (status.demo)
    return (
      <span className={`${chip} text-[rgb(99,109,122)]`} data-testid="demo-badge">
        {t("contacts.mode.demo")}
      </span>
    );
  if (status.dry_run)
    return <span className={`${chip} text-[rgb(99,109,122)]`}>{t("contacts.mode.dryRun")}</span>;
  if (status.test_mode)
    return (
      <span className={`${chip} text-[rgb(99,109,122)]`} data-testid="test-mode-badge">
        <span className="min-w-0 [overflow-wrap:anywhere]">
          {to ? t("contacts.mode.testNot", { to }) : t("contacts.mode.test")}
          {!status.test_inbox_set && t("contacts.mode.testNotSet")}
        </span>
      </span>
    );
  return (
    <span className={`${chip} gap-1.5 font-medium text-red-700`}>
      <span className="min-w-0 [overflow-wrap:anywhere]">{t("contacts.mode.live", { to })}</span>
    </span>
  );
}

function safeJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}
