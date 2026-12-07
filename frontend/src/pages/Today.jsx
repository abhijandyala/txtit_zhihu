import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, CalendarClock, Headphones, Loader2, Mail, MessageSquareReply, Phone, RefreshCw, MessagesSquare } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { api, errMsg } from "../lib/api";
import LearningMoments from "../components/LearningMoments";
import GettingStarted from "../components/GettingStarted";
import { clock } from "../lib/callFeed";
import "../components/landing/landing.css";
import { useT } from "../i18n";

const who = (p) => p?.company || p?.name || "—";
const ACTION_ICON = { reply: MessageSquareReply, invite: CalendarClock, rehearse: MessagesSquare, call: Phone, draft: Mail, first_email: Mail };

// A Booked list panel: a header row (title + count) over hairline-divided rows.
function Section({ title, count, attention = false, children, testid }) {
  return (
    <section className="min-w-0 overflow-hidden rounded-panel border border-hairline bg-white" data-testid={testid}>
      <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4 sm:px-6">
        <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">{title}</h2>
        {count != null && (attention && count > 0
          ? <span className="rounded-md bg-seal-soft px-2 py-0.5 text-[13px] font-medium tabular-nums text-seal-deep">{count}</span>
          : <span className="text-[13px] tabular-nums text-body">{count}</span>)}
      </div>
      <div className="px-2 py-2 sm:px-3">{children}</div>
    </section>
  );
}

const Empty = ({ children }) => <p className="px-3 py-3 text-sm text-body">{children}</p>;

// tone "seal": an attention state (a reply waiting on the owner); "warn": something to fill in
const CHIP_TONE = { seal: "bg-seal-soft text-seal-deep", warn: "bg-amber-50 text-amber-800", plain: "bg-fill text-ink" };
const Chip = ({ children, tone = "plain" }) => (
  <span className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-0.5 text-xs ${CHIP_TONE[tone] || CHIP_TONE.plain}`}>
    {children}
  </span>
);

function Row({ to, icon: Icon, title, detail, badge, testid }) {
  return (
    <Link to={to} className="group flex items-center gap-3 rounded-lg px-3 py-2.5 transition-colors hover:bg-paper" data-testid={testid}>
      {Icon && <Icon className="h-4 w-4 shrink-0 text-body" strokeWidth={1.75} />}
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] text-ink">{title}</p>
        {detail && <p className="truncate text-[13px] text-body">{detail}</p>}
      </div>
      {badge}
      <ArrowRight className="h-4 w-4 shrink-0 text-slate-300 transition-colors group-hover:text-ink" strokeWidth={1.75} />
    </Link>
  );
}

// A briefing line becomes a short heading + its details: split at the first colon, or after the first sentence.
function splitLine(text) {
  const t = (text || "").trim();
  const colon = t.search(/[:：]/);
  // a sentence end: "." + space + capital (not after Co./Ltd./Inc. and the like), or a Chinese 。 (no space after it)
  const stop = t.search(/(?<!\b(?:Co|Ltd|Inc|Corp|LLC|S\.L|Mr|Ms|Dr|St|No|vs))\.(?=\s+[A-Z0-9]|$)|。/);
  const cut = [colon, stop].filter((k) => k > 0 && k < t.length - 2).sort((x, y) => x - y)[0];
  if (cut === undefined) return [t, ""];
  return t[cut] === ":" || t[cut] === "：" ? [t.slice(0, cut), t.slice(cut + 1).trim()] : [t.slice(0, cut + 1), t.slice(cut + 1).trim()];
}

// A big number for the overview row
const Big = ({ value, label, attention = false, testid }) => (
  <div className="min-w-0 px-5 py-5 sm:px-6" data-testid={testid}>
    <p className={`text-[44px] font-light leading-none tracking-[-0.04em] tabular-nums ${attention && value > 0 ? "text-seal" : "text-ink"}`}>{value}</p>
    <p className="mt-2 text-[14px] text-body">{label}</p>
  </div>
);

// Booked's stat: a large light number over a small grey label; vermilion when it calls for action
const Stat = ({ value, label, attention = false }) => (
  <div className="min-w-0">
    <p className={`text-[28px] font-normal leading-none tracking-[-0.03em] tabular-nums ${attention && value > 0 ? "text-seal" : "text-ink"}`}>{value}</p>
    <p className="mt-1.5 text-[13px] text-body">{label}</p>
  </div>
);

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
      <div className="flex h-screen items-center justify-center gap-2 text-sm text-body">
        <Loader2 className="h-5 w-5 animate-spin" /> {t("today.loading")}
      </div>
    );
  if (data.error)
    return (
      <div className="w-full px-4 py-8 sm:px-5 lg:px-6">
        <p className="rounded-panel border border-hairline p-6 text-sm text-body sm:p-8">{t("today.loadFailed")}</p>
      </div>
    );

  const n = data.needs_you;
  const s = data.since;
  const c = data.counts;
  const b = data.briefing || {};
  const lines = (lang === "zh" && b.zh?.length ? b.zh : b.en) || b.zh || [];
  const needsCount = c.replies + c.drafts + c.invites;
  const lessons = [...s.lessons_new.map((l) => ({ ...l, tag: t("today.tag.new") })), ...s.lessons_stronger.map((l) => ({ ...l, tag: t("today.tag.stronger", { n: l.strength }) }))];

  return (
    <div className="w-full space-y-6 px-4 pb-16 pt-6 sm:px-5 lg:px-6 lg:pt-8" data-testid="page-today">
      {/* header */}
      <header className="pb-1">
        <h1 className="break-words text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink sm:text-[40px]">{t("today.title")}</h1>
        <p className="mt-1.5 text-[17px] text-body">
          {fmt.long(`${data.date}T12:00:00`) /* the owner's own date, not this computer's */}
          {data.owner && ` · ${data.owner}`}
        </p>
      </header>

      {b.new_account && data.setup && <GettingStarted setup={data.setup} />}

      {/* start here: the one thing to do first, large */}
      {data.actions.length > 0 && (() => {
        const a = data.actions[0];
        const Icon = ACTION_ICON[a.kind] || ArrowRight;
        return (
          <Link to={a.link} className="group flex items-center gap-5 rounded-panel border border-hairline bg-white px-6 py-6 transition-colors hover:border-ink/25 sm:px-8 sm:py-7" data-testid="top-priority">
            <span className="hidden h-12 w-12 shrink-0 place-items-center rounded-xl bg-fog text-ink sm:grid"><Icon className="h-6 w-6" strokeWidth={1.6} /></span>
            <span className="min-w-0 flex-1">
              <span className="block text-[14px] text-body">{lang === "zh" ? "先做这件" : "Start here"}</span>
              <span className="mt-1 block break-words text-[22px] font-medium leading-snug tracking-[-0.02em] text-ink sm:text-[26px]">{pick(a.en, a.zh)}</span>
            </span>
            <span className="inline-flex h-11 shrink-0 items-center gap-2 rounded-lg bg-seal px-5 text-[15px] font-medium text-white transition-colors group-hover:bg-seal-deep">
              {lang === "zh" ? "去处理" : "Open"} <ArrowRight className="h-4 w-4" strokeWidth={2} />
            </span>
          </Link>
        );
      })()}

      {/* the numbers at a glance */}
      <div className="grid grid-cols-2 divide-hairline overflow-hidden rounded-panel border border-hairline bg-white sm:grid-cols-4 sm:divide-x [&>*:nth-child(n+3)]:border-t [&>*:nth-child(n+3)]:border-hairline sm:[&>*:nth-child(n+3)]:border-t-0" data-testid="today-stats">
        <Big value={needsCount} label={t("today.needsYou")} attention />
        <Big value={data.meetings.length} label={t("today.meetings")} />
        <Big value={c.drafts} label={lang === "zh" ? "封草稿待审" : "Drafts to review"} />
        <Big value={c.lessons_new + c.lessons_stronger} label={t("today.learned")} />
      </div>

      {/* the briefing as short sections, and the next steps beside it */}
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <section className="rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="briefing">
        <div className="flex items-center justify-between gap-4">
          <h2 className="min-w-0 text-[20px] font-medium tracking-[-0.015em] text-ink">{t("today.briefing")}</h2>
          <Button variant="outline" size="icon" onClick={refresh} disabled={refreshing}
            className="h-9 w-9 shrink-0 rounded-lg border-hairline text-body shadow-none hover:bg-paper hover:text-ink"
            data-testid="briefing-refresh" title={t("today.rewrite")} aria-label={t("today.rewrite")}>
            {refreshing ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" strokeWidth={1.75} />}
          </Button>
        </div>
        {b.error ? (
          <p className="mt-5 text-sm text-red-600">{t("today.briefingError", { error: pick(b.error, b.error_zh) })}</p>
        ) : (
          <ul className="mt-6 grid gap-x-10 gap-y-7 md:grid-cols-2" data-testid={`briefing-${lang}`}>
            {lines.map((l, i) => {
              const [head, rest] = splitLine(l);
              return (
                <li key={i} className="min-w-0 border-t border-hairline pt-4">
                  <p className="break-words text-[17px] font-medium leading-snug tracking-[-0.01em] text-ink">{head}</p>
                  {rest && <p className="mt-1.5 break-words text-[15px] leading-relaxed text-body">{rest}</p>}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* next steps: the order to do them in */}
      {data.actions.length > 0 && (
        <section className="overflow-hidden rounded-panel border border-hairline bg-white" data-testid="next-actions">
          <div className="border-b border-hairline px-5 py-4 sm:px-6">
            <h2 className="text-[20px] font-medium tracking-[-0.015em] text-ink">{t("today.nextActions")}</h2>
          </div>
          <ol className="divide-y divide-hairline">
            {data.actions.map((a, i) => {
              const Icon = ACTION_ICON[a.kind] || ArrowRight;
              return (
                <li key={i}>
                  <Link to={a.link} className="group flex items-center gap-4 px-5 py-4 transition-colors hover:bg-paper sm:px-6" data-testid="next-action">
                    <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-fog text-[13px] font-medium tabular-nums text-ink">{i + 1}</span>
                    <span className="min-w-0 flex-1 break-words text-[15px] leading-relaxed text-ink">{pick(a.en, a.zh)}</span>
                    <Icon className="hidden h-4 w-4 shrink-0 text-body sm:block" strokeWidth={1.75} />
                    <ArrowRight className="h-4 w-4 shrink-0 text-slate-300 transition-colors group-hover:text-ink" strokeWidth={1.75} />
                  </Link>
                </li>
              );
            })}
          </ol>
        </section>
      )}
      </div>

      {data.moments?.length > 0 && <LearningMoments moments={data.moments} />}

      <div className="grid gap-6 lg:grid-cols-2 2xl:grid-cols-4">
        <Section title={t("today.needsYou")} count={needsCount} attention testid="needs-you">
          {needsCount === 0 && <Empty>{t("today.nothingWaiting")}</Empty>}
          {n.replies.map((r, i) => (
            <Row key={`r${i}`} to={r.link} icon={MessageSquareReply} title={t("today.replied", { who: who(r.contact) })} detail={country(r.contact?.country)}
              badge={<Chip tone={r.intent === "not_now" ? "plain" : "seal"}>{t(["interested", "wants_call", "proposes_time", "question", "not_now"].includes(r.intent) ? `today.intent.${r.intent}` : "today.intent.other")}</Chip>} testid="needs-reply" />
          ))}
          {n.invites.map((m) => (
            <Row key={m.id} to={m.link} icon={CalendarClock} title={t("today.inviteToApprove", { who: who(m.contact) })}
              detail={`${pick(m.ours, m.ours_zh)} · ${t("today.theirTime", { time: pick(m.theirs, m.theirs_zh) })}${m.outside_hours ? ` · ${t("today.outsideHours")}` : ""}`} testid="needs-invite" />
          ))}
          {n.drafts.map((d) => (
            <Row key={d.id} to={d.link} icon={Mail} title={t("today.draftTo", { kind: t(`today.draft.${d.kind}`), who: who(d.contact) })} detail={d.subject}
              badge={d.has_placeholder ? <Chip tone="warn">{t("today.fillConfirm")}</Chip> : null}
              testid="needs-draft" />
          ))}
        </Section>

        <Section title={t("today.meetings")} count={data.meetings.length} testid="meetings-today">
          {data.meetings.length === 0 && <Empty>{t("today.noMeetings")}</Empty>}
          {data.meetings.map((m) => (
            <Row key={m.id} to={m.link} icon={CalendarClock} title={`${pick(m.ours, m.ours_zh)} · ${who(m.contact)}`}
              detail={`${t("today.theirTimeLabel", { time: pick(m.theirs, m.theirs_zh) })}${m.status === "pending" ? ` · ${t("today.inviteNotSent")}` : ""}`} testid="meeting-today" />
          ))}
        </Section>

        <Section title={t("today.since")} testid="since-yesterday">
          {/* Booked's stat row: four numbers, hairline-separated */}
          <div className="mx-1 mb-2 grid grid-cols-2 gap-x-4 gap-y-5 border-b border-hairline px-2 pb-5 pt-3 sm:grid-cols-4">
            {[
              [c.emails_sent, "emails"],
              [c.replies_received, "replies"],
              [c.calls, "calls"],
              [c.lessons_new + c.lessons_stronger, "lessons"],
            ].map(([v, k]) => (
              <Stat key={k} value={v} label={t(`today.stat.${k}`)} />
            ))}
          </div>
          {s.calls.map((k) => (
            <Row key={k.id} to="/calls" icon={k.channel === "phone" ? Phone : k.channel === "rehearsal" ? MessagesSquare : Headphones}
              title={`${t(`calls.channel.${k.channel}`)} · ${who(k.contact)}`}
              detail={pick(k.summary, k.summary_zh) || k.status}
              badge={k.outcome ? <Chip>{t(`calls.outcome.${k.outcome}`)} · <span className="tabular-nums">{clock(k.duration_s)}</span></Chip> : null}
              testid="since-call" />
          ))}
        </Section>

        <Section title={t("today.learned")} count={lessons.length} testid="since-lessons">
          {lessons.length === 0 && <Empty>{t("today.noLessons")}</Empty>}
          {lessons.length > 0 && (
            <ul className="divide-y divide-hairline px-3">
              {lessons.slice(0, 8).map((l) => (
                <li key={l.id} className="flex items-start gap-3 py-2.5 text-sm leading-relaxed text-ink">
                  <span className="mt-0.5 shrink-0 whitespace-nowrap rounded-md bg-fill px-1.5 py-px text-[11px] text-ink">{l.tag}</span>
                  <span className="min-w-0">
                    {pick(l.title, l.zh)}
                    {l.source !== "conversation" && (
                      <span className="ml-1.5 whitespace-nowrap rounded-md border border-hairline px-1.5 py-px text-[11px] text-body">
                        {l.source === "practice" ? t("today.src.practice") : t("today.src.zhihu")}
                      </span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {lessons.length > 0 && (
            <Link to={`/playbook?glow=${[...s.lessons_new, ...s.lessons_stronger].map((l) => l.id).join(",")}`}
              className="mx-3 mb-2 mt-2 inline-block text-sm text-ink underline decoration-hairline underline-offset-4 transition-colors hover:decoration-ink" data-testid="today-glow">
              {t("today.showPlaybook")}
            </Link>
          )}
        </Section>
      </div>
    </div>
  );
}
