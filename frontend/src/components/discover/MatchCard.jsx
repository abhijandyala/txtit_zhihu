import { Check, ExternalLink, Globe, Loader2, Mail, Phone, Sparkles, UserRound } from "lucide-react";
import { Button } from "../ui/button";
import { useT } from "../../i18n";

const host = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

const scoreColor = (s) => (s >= 80 ? "#0F766E" : s >= 60 ? "#B45309" : "#94A3B8");

// A space before the link lets it move to the next line instead of sticking out past the edge.
const Source = ({ url }) => (
  <>
  {" "}
  <a href={url} target="_blank" rel="noreferrer" className="ml-1 inline-flex max-w-full items-center gap-0.5 align-bottom text-xs text-blue-700 hover:underline">
    <span className="truncate">{host(url)}</span>
    <ExternalLink className="h-3 w-3 shrink-0" />
  </a>
  </>
);

// One ranked match: who they are, why they fit (with sources), how to reach them.
export default function MatchCard({ match, rank, busy, onSave, onBrief }) {
  const { t, pick, lang, country } = useT();
  const k = match.contacts || {};
  const emails = (k.emails || []).filter((e) => e.kind !== "privacy");
  const saved = !!match.saved;

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5" data-testid={`match-${rank}`}>
      <header className="flex flex-wrap items-start gap-3">
        <span className="mt-0.5 text-sm font-semibold text-slate-400">#{rank + 1}</span>
        <div className="min-w-0 flex-1">
          <h3 className="font-display text-lg font-semibold text-slate-900">{match.name}</h3>
          <p className="text-sm text-slate-500">
            {[match.city, country(match.country)].filter(Boolean).join(", ")} · <span className="capitalize">{t(`discover.kind.${match.kind}`)}</span> ·{" "}
            <a href={match.website} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
              {host(match.website)}
            </a>
          </p>
        </div>
        <div className="w-28 text-right">
          <p className="text-2xl font-semibold" style={{ color: scoreColor(match.fit_score) }}>
            {match.fit_score}
            <span className="text-xs font-normal text-slate-400">{t("discover.fitSuffix")}</span>
          </p>
          <div className="mt-1 h-1.5 rounded-full bg-slate-100">
            <div className="h-1.5 rounded-full" style={{ width: `${match.fit_score}%`, background: scoreColor(match.fit_score) }} />
          </div>
        </div>
      </header>

      {match.summary && <p className="mt-3 text-sm text-slate-700">{pick(match.summary, match.summary_zh)}</p>}

      <div className="mt-3 grid gap-4 md:grid-cols-2 [&>*]:min-w-0">
        <section>
          <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("discover.whyFit")}</h4>
          <ul className="space-y-1.5 text-sm">
            {(match.reasons || []).map((r, i) => (
              <li key={i} className="text-slate-700">
                <span className="text-teal-700">+</span> {pick(r.text, r.zh)}
                <Source url={r.url} />
              </li>
            ))}
            {(lang === "zh" && match.concerns_zh?.length ? match.concerns_zh : match.concerns || []).map((c, i) => (
              <li key={`c${i}`} className="text-slate-500">
                <span className="text-amber-600">−</span> {c}
              </li>
            ))}
          </ul>
        </section>
        <section className="space-y-1.5 text-sm" data-testid={`contacts-${rank}`}>
          <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{t("discover.publicContacts")}</h4>
          {emails.slice(0, 3).map((e) => (
            <p key={e.value} className="flex flex-wrap items-center gap-1.5 text-slate-700">
              <Mail className="h-3.5 w-3.5 text-slate-400" /> {e.value}
              {e.kind === "role" && <span className="rounded bg-slate-100 px-1.5 text-xs text-slate-600">{t("discover.teamInbox")}</span>}
              <Source url={e.source} />
            </p>
          ))}
          {(k.phones || []).slice(0, 2).map((p) => (
            <p key={p.value} className="flex flex-wrap items-center gap-1.5 text-slate-700">
              <Phone className="h-3.5 w-3.5 text-slate-400" /> {p.value}
              <Source url={p.source} />
            </p>
          ))}
          {(k.people || []).map((p) => (
            <p key={p.name} className="flex flex-wrap items-center gap-1.5 text-slate-700">
              <UserRound className="h-3.5 w-3.5 text-slate-400" /> {p.name}{p.role && `, ${pick(p.role, p.role_zh)}`}
              <Source url={p.source} />
            </p>
          ))}
          {k.contact_page && (
            <p className="flex min-w-0 items-center gap-1.5">
              <Globe className="h-3.5 w-3.5 text-slate-400" />
              <a href={k.contact_page} target="_blank" rel="noreferrer" className="min-w-0 break-all text-blue-700 hover:underline">
                {t("discover.contactPage")}
              </a>
            </p>
          )}
          {!emails.length && !(k.phones || []).length && !k.contact_page && (
            <p className="text-slate-400">{t("discover.nonePublished")}</p>
          )}
        </section>
      </div>

      {match.talking_point && (
        <blockquote className="mt-4 border-l-2 border-teal-600 pl-3 text-sm italic text-slate-600">
          {t("discover.openingLine")}: “{pick(match.talking_point, match.talking_point_zh)}”
        </blockquote>
      )}

      <footer className="mt-4 flex gap-2">
        <Button variant="outline" size="sm" disabled={busy || saved} onClick={onSave} data-testid={`save-${rank}`}>
          {busy === "save" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : saved && <Check className="mr-1.5 h-3.5 w-3.5" />}
          {saved ? t("discover.savedToPlaybook") : t("discover.saveToPlaybook")}
        </Button>
        <Button size="sm" disabled={!!busy} onClick={onBrief} data-testid={`brief-${rank}`} className="bg-slate-900 text-white hover:bg-slate-800">
          {busy === "brief" ? <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" /> : <Sparkles className="mr-1.5 h-3.5 w-3.5" />}
          {t("discover.briefMe")}
        </Button>
      </footer>
    </article>
  );
}
