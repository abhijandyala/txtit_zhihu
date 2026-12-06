import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, CalendarClock, Headphones, Loader2, Mail, MessageSquareReply, Phone, RefreshCw, Sparkles, Bot } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { api, errMsg } from "../lib/api";
import LearningMoments from "../components/LearningMoments";
import GettingStarted from "../components/GettingStarted";
import { clock } from "../lib/callFeed";
import { useT } from "../i18n";

const who = (p) => p?.company || p?.name || "—";
const ACTION_ICON = { reply: MessageSquareReply, invite: CalendarClock, rehearse: Bot, call: Phone, draft: Mail, first_email: Mail };

function Section({ title, count, children, testid }) {
  return (
    <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5" data-testid={testid}>
      <h2 className="mb-3 flex items-center gap-2 font-display text-base font-semibold text-slate-900">
        {title}
        {count != null && <span className="rounded-full bg-slate-100 px-2 text-xs text-slate-600">{count}</span>}
      </h2>
      {children}
    </section>
  );
}

function Row({ to, icon: Icon, title, detail, badge, testid }) {
  return (
    <Link to={to} className="flex items-center gap-3 rounded-lg px-2 py-2 hover:bg-slate-50" data-testid={testid}>
      {Icon && <Icon className="h-4 w-4 shrink-0 text-teal-700" />}
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-slate-900">{title}</p>
        {detail && <p className="truncate text-xs text-slate-500">{detail}</p>}
      </div>
      {badge}
      <ArrowRight className="h-4 w-4 text-slate-300" />
    </Link>
  );
}

// Today: the owner's morning view. The briefing on top, then what needs them, today's meetings, and what
// happened since yesterday. Every item opens the place to act on it.
export default function Today() {
  const [data, setData] = useState(null);
  const { t, lang, pick, fmt, country } = useT();
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (refresh = false) => {
    const { data } = await api.get("/today", { params: refresh ? { refresh: true } : {} });
    setData(data);
  }, []);

  useEffect(() => {
    load().catch((e) => {
      toast.error(errMsg(e));
      setData({ error: true });
    });
  }, [load]);

  const refresh = async () => {
    setRefreshing(true);
    try {
      await load(true);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setRefreshing(false);
    }
  };

  if (!data)
    return (
      <div className="flex h-screen items-center justify-center gap-2 text-sm text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin" /> {t("today.loading")}
      </div>
    );
  if (data.error) return <div className="p-10 text-sm text-slate-500">{t("today.loadFailed")}</div>;

  const n = data.needs_you;
  const s = data.since;
  const c = data.counts;
  const b = data.briefing || {};
  const lines = (lang === "zh" && b.zh?.length ? b.zh : b.en) || b.zh || [];
  const needsCount = c.replies + c.drafts + c.invites;

  return (
    <div className="mx-auto max-w-5xl px-8 py-10" data-testid="page-today">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="font-display text-3xl font-bold text-slate-900">
            {t("today.title")}
          </h1>
          <p className="mt-1 text-slate-600">
            {fmt.long(`${data.date}T12:00:00`) /* the owner's own date, not this computer's */}
            {data.owner && ` · ${data.owner}`}
          </p>
        </div>
      </div>

      {/* the briefing */}
      <div className="mt-6 rounded-2xl border border-teal-200 bg-gradient-to-br from-teal-50 to-white p-6" data-testid="briefing">
        <div className="mb-3 flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-teal-700" />
          <p className="text-sm font-semibold text-teal-900">{t("today.briefing")}</p>
          <div className="ml-auto flex items-center gap-1 text-xs">
            <Button variant="ghost" size="sm" onClick={refresh} disabled={refreshing} className="h-7 px-2" data-testid="briefing-refresh" title={t("today.rewrite")} aria-label={t("today.rewrite")}>
              {refreshing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
            </Button>
          </div>
        </div>
        {b.error ? (
          <p className="text-sm text-red-600">{t("today.briefingError", { error: pick(b.error, b.error_zh) })}</p>
        ) : (
          <ul className="space-y-1.5" data-testid={`briefing-${lang}`}>
            {lines.map((l, i) => (
              <li key={i} className="flex gap-2 text-[15px] leading-relaxed text-slate-800">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-500" />
                {l}
              </li>
            ))}
          </ul>
        )}
        {b.written_at && (
          <p className="mt-3 text-xs text-slate-400">
            {t("today.writtenAt", { time: fmt.time(b.written_at) })}
          </p>
        )}
      </div>

      {b.new_account && data.setup && (
        <div className="mt-6">
          <GettingStarted setup={data.setup} />
        </div>
      )}

      {/* next actions */}
      {data.actions.length > 0 && (
        <div className="mt-6" data-testid="next-actions">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t("today.nextActions")}</p>
          <div className="grid gap-2 sm:grid-cols-2">
            {data.actions.map((a, i) => {
              const Icon = ACTION_ICON[a.kind] || ArrowRight;
              return (
                <Link key={i} to={a.link} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 hover:border-teal-300 hover:bg-teal-50/40" data-testid="next-action">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">{i + 1}</span>
                  <Icon className="h-4 w-4 shrink-0 text-teal-700" />
                  <span className="text-sm text-slate-800">{pick(a.en, a.zh)}</span>
                </Link>
              );
            })}
          </div>
        </div>
      )}

      {data.moments?.length > 0 && (
        <div className="mt-6">
          <LearningMoments moments={data.moments} />
        </div>
      )}

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Section title={t("today.needsYou")} count={needsCount} testid="needs-you">
          {needsCount === 0 && <p className="text-sm text-slate-500">{t("today.nothingWaiting")}</p>}
          {n.replies.map((r, i) => (
            <Row key={`r${i}`} to={r.link} icon={MessageSquareReply} title={t("today.replied", { who: who(r.contact) })} detail={country(r.contact?.country)}
              badge={<span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs text-teal-800">{t(["interested", "wants_call", "proposes_time", "question", "not_now"].includes(r.intent) ? `today.intent.${r.intent}` : "today.intent.other")}</span>} testid="needs-reply" />
          ))}
          {n.invites.map((m) => (
            <Row key={m.id} to={m.link} icon={CalendarClock} title={t("today.inviteToApprove", { who: who(m.contact) })}
              detail={`${pick(m.ours, m.ours_zh)} · ${t("today.theirTime", { time: pick(m.theirs, m.theirs_zh) })}${m.outside_hours ? ` · ${t("today.outsideHours")}` : ""}`} testid="needs-invite" />
          ))}
          {n.drafts.map((d) => (
            <Row key={d.id} to={d.link} icon={Mail} title={t("today.draftTo", { kind: t(`today.draft.${d.kind}`), who: who(d.contact) })} detail={d.subject}
              badge={d.has_placeholder ? <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-800">{t("today.fillConfirm")}</span> : null}
              testid="needs-draft" />
          ))}
        </Section>

        <Section title={t("today.meetings")} count={data.meetings.length} testid="meetings-today">
          {data.meetings.length === 0 && <p className="text-sm text-slate-500">{t("today.noMeetings")}</p>}
          {data.meetings.map((m) => (
            <Row key={m.id} to={m.link} icon={CalendarClock} title={`${pick(m.ours, m.ours_zh)} · ${who(m.contact)}`}
              detail={`${t("today.theirTimeLabel", { time: pick(m.theirs, m.theirs_zh) })}${m.status === "pending" ? ` · ${t("today.inviteNotSent")}` : ""}`} testid="meeting-today" />
          ))}
        </Section>

        <Section title={t("today.since")} testid="since-yesterday">
          <div className="mb-3 grid grid-cols-4 gap-2 text-center">
            {[
              [c.emails_sent, "emails"],
              [c.replies_received, "replies"],
              [c.calls, "calls"],
              [c.lessons_new + c.lessons_stronger, "lessons"],
            ].map(([v, k]) => (
              <div key={k} className="rounded-lg bg-slate-50 py-2">
                <p className="font-display text-xl font-semibold text-slate-900">{v}</p>
                <p className="text-[11px] text-slate-500">{t(`today.stat.${k}`)}</p>
              </div>
            ))}
          </div>
          {s.calls.map((k) => (
            <Row key={k.id} to="/calls" icon={k.channel === "phone" ? Phone : k.channel === "rehearsal" ? Bot : Headphones}
              title={`${t(`calls.channel.${k.channel}`)} · ${who(k.contact)}`}
              detail={pick(k.summary, k.summary_zh) || k.status}
              badge={k.outcome ? <span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs text-teal-800">{t(`calls.outcome.${k.outcome}`)} · {clock(k.duration_s)}</span> : null}
              testid="since-call" />
          ))}
        </Section>

        <Section title={t("today.learned")} count={s.lessons_new.length + s.lessons_stronger.length} testid="since-lessons">
          {s.lessons_new.length + s.lessons_stronger.length === 0 && <p className="text-sm text-slate-500">{t("today.noLessons")}</p>}
          <ul className="space-y-1.5">
            {[...s.lessons_new.map((l) => ({ ...l, tag: t("today.tag.new") })), ...s.lessons_stronger.map((l) => ({ ...l, tag: t("today.tag.stronger", { n: l.strength }) }))].slice(0, 8).map((l) => (
              <li key={l.id} className="flex gap-2 text-sm text-slate-700">
                <span className="mt-0.5 shrink-0 rounded bg-teal-100 px-1.5 text-[10px] font-medium text-teal-800">{l.tag}</span>
                <span>
                  {pick(l.title, l.zh)}
                  {l.source !== "conversation" && (
                    <span className={`ml-1 rounded px-1 text-[10px] ${l.source === "practice" ? "bg-violet-100 text-violet-700" : "bg-sky-100 text-sky-700"}`}>
                      {l.source === "practice" ? t("today.src.practice") : t("today.src.zhihu")}
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
          {s.lessons_new.length + s.lessons_stronger.length > 0 && (
            <Link to={`/playbook?glow=${[...s.lessons_new, ...s.lessons_stronger].map((l) => l.id).join(",")}`} className="mt-3 inline-block text-sm text-teal-700 hover:underline" data-testid="today-glow">
              {t("today.showPlaybook")}
            </Link>
          )}
        </Section>
      </div>
    </div>
  );
}
