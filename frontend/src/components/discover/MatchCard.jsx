import { Check, ExternalLink, Globe, Loader2, Mail, Phone, FileText, UserRound } from "lucide-react";
import { Button } from "../ui/button";
import { useT } from "../../i18n";

const host = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

// The fit score stays monochrome (strong fits in ink, weaker ones grey); the card's one vermilion mark is its
// primary action, Save to playbook.
const scoreTone = (s) => (s >= 60 ? "#27292D" : "#A8A8AE");

const LABEL = "mb-3 text-[14px] font-medium text-ink";
const ICON = "h-4 w-4 shrink-0 text-body";

// A space before the link lets it move to the next line instead of sticking out past the edge.
const Source = ({ url }) => (
  <>
  {" "}
  <a
    href={url}
    target="_blank"
    rel="noreferrer"
    className="ml-1 inline-flex max-w-full items-center gap-1 align-bottom text-[12px] text-body underline decoration-hairline underline-offset-4 hover:text-ink hover:decoration-ink"
  >
    <span className="truncate">{host(url)}</span>
    <ExternalLink className="h-3 w-3 shrink-0" strokeWidth={1.75} />
  </a>
  </>
);

// One ranked match: who they are, why they fit (with sources), how to reach them.
export default function MatchCard({ match, rank, busy, onSave, onBrief }) {
  const { t, pick, lang, country } = useT();
  const k = match.contacts || {};
  const emails = (k.emails || []).filter((e) => e.kind !== "privacy");
  const saved = !!match.saved;
  const tone = scoreTone(match.fit_score);

  return (
    <article className="rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid={`match-${rank}`}>
      <header className="flex flex-wrap items-start gap-x-4 gap-y-4">
        <span className="mt-[3px] shrink-0 text-[14px] tabular-nums text-slate-400">#{rank + 1}</span>
        <div className="min-w-0 flex-1 basis-56">
          <h3 className="break-words text-[18px] font-medium leading-snug tracking-[-0.01em] text-ink">{match.name}</h3>
          <p className="mt-1 text-[14px] text-body">
            {[match.city, country(match.country)].filter(Boolean).join(", ")} · <span className="capitalize">{t(`discover.kind.${match.kind}`)}</span> ·{" "}
            <a href={match.website} target="_blank" rel="noreferrer" className="break-words text-ink underline decoration-hairline underline-offset-4 hover:decoration-ink">
              {host(match.website)}
            </a>
          </p>
        </div>
        <div className="w-32 shrink-0 sm:text-right">
          <p className="flex items-baseline gap-1 sm:justify-end">
            <span className="text-[32px] font-normal leading-none tracking-[-0.03em] tabular-nums" style={{ color: tone }}>
              {match.fit_score}
            </span>
            <span className="text-[12px] text-body">{t("discover.fitSuffix")}</span>
          </p>
          <div className="mt-2.5 h-[3px] overflow-hidden rounded-full bg-hairline">
            <div className="h-full rounded-full" style={{ width: `${match.fit_score}%`, background: tone }} />
          </div>
        </div>
      </header>

      {match.summary && <p className="mt-5 text-[15px] leading-relaxed text-body">{pick(match.summary, match.summary_zh)}</p>}

      <div className="mt-6 grid gap-6 border-t border-hairline pt-6 md:grid-cols-2 md:gap-8 lg:grid-cols-1 xl:grid-cols-2 [&>*]:min-w-0">
        <section>
          <h4 className={LABEL}>{t("discover.whyFit")}</h4>
          <ul className="space-y-2.5 text-[14px] leading-relaxed">
            {(match.reasons || []).map((r, i) => (
              <li key={i} className="flex gap-2.5 text-ink">
                <span className="w-3 shrink-0 text-center text-ink" aria-hidden="true">+</span>
                <span className="min-w-0">
                  {pick(r.text, r.zh)}
                  <Source url={r.url} />
                </span>
              </li>
            ))}
            {(lang === "zh" && match.concerns_zh?.length ? match.concerns_zh : match.concerns || []).map((c, i) => (
              <li key={`c${i}`} className="flex gap-2.5 text-body">
                <span className="w-3 shrink-0 text-center text-slate-400" aria-hidden="true">−</span>
                <span className="min-w-0">{c}</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="space-y-2 text-[14px]" data-testid={`contacts-${rank}`}>
          <h4 className={LABEL}>{t("discover.publicContacts")}</h4>
          {emails.slice(0, 3).map((e) => (
            <p key={e.value} className="flex min-w-0 flex-wrap items-center gap-2 text-ink">
              <Mail className={ICON} strokeWidth={1.75} /> <span className="min-w-0 break-words">{e.value}</span>
              {e.kind === "role" && <span className="rounded-md bg-fill px-1.5 py-0.5 text-[12px] text-body">{t("discover.teamInbox")}</span>}
              <Source url={e.source} />
            </p>
          ))}
          {(k.phones || []).slice(0, 2).map((p) => (
            <p key={p.value} className="flex flex-wrap items-center gap-2 tabular-nums text-ink">
              <Phone className={ICON} strokeWidth={1.75} /> {p.value}
              <Source url={p.source} />
            </p>
          ))}
          {(k.people || []).map((p) => (
            <p key={p.name} className="flex flex-wrap items-center gap-2 text-ink">
              <UserRound className={ICON} strokeWidth={1.75} /> {p.name}{p.role && `, ${pick(p.role, p.role_zh)}`}
              <Source url={p.source} />
            </p>
          ))}
          {k.contact_page && (
            <p className="flex min-w-0 items-center gap-2">
              <Globe className={ICON} strokeWidth={1.75} />
              <a href={k.contact_page} target="_blank" rel="noreferrer" className="min-w-0 break-all text-ink underline decoration-hairline underline-offset-4 hover:decoration-ink">
                {t("discover.contactPage")}
              </a>
            </p>
          )}
          {!emails.length && !(k.phones || []).length && !k.contact_page && (
            <p className="text-body">{t("discover.nonePublished")}</p>
          )}
        </section>
      </div>

      {match.talking_point && (
        <blockquote className="mt-6 rounded-lg bg-paper px-4 py-3.5 text-[14px] leading-relaxed text-body">
          <span className="font-medium text-ink">{t("discover.openingLine")}:</span> “{pick(match.talking_point, match.talking_point_zh)}”
        </blockquote>
      )}

      <footer className="mt-6 flex flex-wrap gap-2">
        <Button
          disabled={busy || saved}
          onClick={onSave}
          data-testid={`save-${rank}`}
          className={`h-9 rounded-lg px-4 text-[14px] font-medium shadow-none focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2 ${
            saved ? "border border-hairline bg-fill text-ink disabled:opacity-100" : "bg-seal text-white hover:bg-seal-deep"
          }`}
        >
          {busy === "save" ? <Loader2 className="h-4 w-4 animate-spin" /> : saved && <Check className="h-4 w-4" strokeWidth={2} />}
          {saved ? t("discover.savedToPlaybook") : t("discover.saveToPlaybook")}
        </Button>
        <Button
          variant="outline"
          disabled={!!busy}
          onClick={onBrief}
          data-testid={`brief-${rank}`}
          className="h-9 rounded-lg border-hairline bg-white px-4 text-[14px] font-normal text-ink shadow-none hover:bg-fill hover:text-ink"
        >
          {busy === "brief" ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" strokeWidth={1.75} />}
          {t("discover.briefMe")}
        </Button>
      </footer>
    </article>
  );
}
