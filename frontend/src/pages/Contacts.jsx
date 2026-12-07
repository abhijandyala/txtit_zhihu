import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Loader2, Mail, Phone, FileText } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import BriefingModal from "../components/BriefingModal";
import ContactPanel from "../components/outreach/ContactPanel";
import { api, errMsg } from "../lib/api";
import { useT } from "../i18n";
import LoadError from "../components/LoadError";
import { useStrings } from "../components/landing/shared";
import "../components/landing/landing.css";

// Booked's table language: quiet header row, hairline dividers, ink names, body-grey cells.
const TH = "px-5 py-2.5 text-[13px] font-normal";
const TD = "px-5 py-3.5 align-top";
const CHIP = "inline-flex max-w-full items-center gap-1.5 rounded-md px-2 py-0.5 text-xs leading-5";

// Where the conversation stands, in a few words (a Booked status chip: ink when booked, vermilion-soft when it needs
// you, fill otherwise).
function OutreachLabel({ s }) {
  const { t } = useT();
  if (!s) return null;
  let text = "";
  let tone = "fill"; // fill | ink | hot (vermilion-soft: they want a call / proposed a time / a time is agreed)
  if (s.meeting === "invited") {
    text = t("contacts.status.booked");
    tone = "ink";
  } else if (s.meeting === "pending") {
    text = t("contacts.status.agreed");
    tone = "hot";
  } else if (s.last.direction === "in") {
    text = s.last.intent ? t(`contacts.intent.${s.last.intent}`) : t("contacts.status.replied");
    if (["wants_call", "proposes_time"].includes(s.last.intent)) tone = "hot";
  } else if (s.last.status === "sent") text = t("contacts.status.waiting");
  else if (s.drafts) text = t("contacts.status.draft");
  if (!text) return null;
  return (
    <p className="mt-1.5">
      <span className={`${CHIP} ${tone === "ink" ? "bg-ink text-white" : tone === "hot" ? "bg-seal-soft font-medium text-seal-deep" : "bg-fill text-ink"}`}>
        {text}
      </span>
    </p>
  );
}

// Fit score: an ink number with a tiny bar under the score's share of 100.
function Fit({ value, compact = false }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  return (
    <span className="inline-flex items-center gap-2 align-middle">
      <span className={`tabular-nums text-ink ${compact ? "text-xs font-medium" : "text-[15px]"}`}>{value}</span>
      {!compact && (
        <span className="h-1 w-10 overflow-hidden rounded-full bg-hairline" aria-hidden="true">
          <span className="block h-full rounded-full bg-ink" style={{ width: `${pct}%` }} />
        </span>
      )}
    </span>
  );
}

// Everyone in the playbook you could contact, with their company, country and how to reach them.
export default function Contacts() {
  const { t, pick, person, country: countryName } = useT();
  const s = useStrings({ en: { list: "All contacts" }, zh: { list: "全部联系人" } });
  const [graph, setGraph] = useState(null);
  const [briefFor, setBriefFor] = useState(null);
  const [open, setOpen] = useState(null); // contact id with the panel open
  const [summary, setSummary] = useState({ contacts: {} });
  const [params, setParams] = useSearchParams();
  const [startCall, setStartCall] = useState(null);

  const loadSummary = () =>
    api.get("/outreach/summary").then(({ data }) => setSummary(data)).catch(() => {});

  const [loadErr, setLoadErr] = useState(null);
  const loadGraph = () => {
    setLoadErr(null);
    api
      .get("/playbook/graph")
      .then(({ data }) => setGraph(data))
      .catch((e) => setLoadErr(errMsg(e)));
  };
  useEffect(() => {
    loadGraph();
    loadSummary();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const rows = useMemo(() => {
    if (!graph) return [];
    const byId = Object.fromEntries(graph.nodes.map((n) => [n.id, n]));
    const out = (id, kind) => graph.links.filter((l) => l.src === id && l.kind === kind).map((l) => byId[l.dst]).filter(Boolean);
    const talked = new Set(graph.links.filter((l) => l.kind === "about").map((l) => l.dst));
    return graph.nodes
      .filter((n) => n.kind === "contact")
      .map((c) => {
        const company = out(c.id, "works_at")[0];
        const country = out(c.id, "in_country")[0] || (company && out(company.id, "in_country")[0]);
        return { c, company, country, talked: talked.has(c.id) };
      })
      .sort((a, b) => (b.company?.data?.fit_score || 0) - (a.company?.data?.fit_score || 0));
  }, [graph]);

  // ?open=<contact id> (from Today) opens that contact; &call=rehearsal|browser also starts a call
  useEffect(() => {
    const id = params.get("open");
    if (!graph || !id) return;
    if (rows.some((r) => r.c.id === id)) {
      setOpen(id);
      setStartCall(params.get("call"));
    } else toast.error(t("contacts.notInPlaybook"));
    setParams({}, { replace: true });
  }, [graph]); // eslint-disable-line react-hooks/exhaustive-deps

  if (loadErr) return <LoadError error={loadErr} onRetry={loadGraph} />;
  if (!graph)
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      </div>
    );

  // the columns that fold away into the contact cell: on phones, and on wide screens while the panel is open
  const col = `hidden md:table-cell ${open ? "xl:hidden" : ""}`;

  return (
    <div className={`w-full px-4 py-8 sm:px-5 sm:py-8 lg:px-6 ${open ? "xl:ml-0 xl:mr-[48rem] xl:max-w-none xl:px-6" : ""}`} data-testid="page-contacts">
      <div className={`flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between ${open ? "xl:flex-col xl:items-start" : ""}`}>
        <div className="min-w-0">
          <h1 className="break-words text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink sm:text-[40px]">
            {t("contacts.title")}
          </h1>
        </div>
        <Link
          to="/discover"
          className="inline-flex h-9 shrink-0 items-center gap-1.5 self-start rounded-lg border border-hairline bg-white px-4 text-[13px] font-medium text-ink transition-colors hover:bg-canvas sm:self-auto"
        >
          {t("contacts.findMore")}
        </Link>
      </div>

      {rows.length === 0 ? (
        <div className="mt-8 rounded-panel border border-hairline bg-white p-8 text-center text-sm text-body">
          {t("contacts.emptyPre")}{" "}
          <Link to="/discover" className="text-ink underline decoration-slate-300 underline-offset-4 hover:decoration-ink">
            {t("contacts.emptyLink")}
          </Link>{" "}
          {t("contacts.emptyPost")}
        </div>
      ) : (
        <section className="mt-8 overflow-hidden rounded-panel border border-hairline bg-white">
          <div className="flex items-baseline justify-between border-b border-hairline px-5 py-4">
            <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">{s.list}</h2>
            <span className="text-sm tabular-nums text-body">{rows.length}</span>
          </div>
          <div className="overflow-x-auto">
            <table className={`w-full text-left text-sm md:min-w-[760px] ${open ? "xl:min-w-0" : ""}`} data-testid="contacts-table">
              <thead>
                <tr className="border-b border-hairline text-body">
                  <th className={TH}>{t("contacts.col.contact")}</th>
                  <th className={`${TH} ${col}`}>{t("contacts.col.company")}</th>
                  <th className={`${TH} ${col}`}>{t("contacts.col.country")}</th>
                  <th className={`${TH} ${col}`}>{t("contacts.col.fit")}</th>
                  <th className={`${TH} ${col}`}>{t("contacts.col.reach")}</th>
                  <th className={`${TH} ${open ? "xl:hidden" : ""}`} />
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {rows.map(({ c, company, country, talked }) => {
                  const d = c.data || {};
                  const fit = company?.data?.fit_score;
                  const selected = open === c.id;
                  const where = [company?.title, countryName(country?.title)].filter(Boolean).join(" · ");
                  return (
                    <tr
                      key={c.id}
                      data-testid="contact-row"
                      aria-current={selected ? "true" : undefined}
                      className={`cursor-pointer transition-colors ${selected ? "bg-canvas" : "hover:bg-paper"}`}
                      onClick={() => setOpen(c.id)}
                    >
                      <td className={`${TD} ${selected ? "shadow-[inset_2px_0_0_#27292D]" : ""}`}>
                        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 font-medium text-ink">
                          {summary.contacts[c.id]?.needs_reply && (
                            <span className="h-2 w-2 shrink-0 rounded-full bg-seal" title={t("contacts.newReply")} data-testid="reply-dot" />
                          )}
                          <span className="min-w-0 break-words">{person(c.title)}</span>
                          {((d.email && (summary.blocked || []).includes(d.email.trim().toLowerCase())) ||
                            (d.phone && (summary.blocked || []).includes("tel:" + d.phone.replace(/[^\d+]/g, "")))) && (
                            <span className="rounded-md bg-fill px-1.5 py-px text-[11px] font-medium leading-4 text-red-700" data-testid="dnc-row-chip">
                              {t("contacts.dncChip")}
                            </span>
                          )}
                        </p>
                        <OutreachLabel s={summary.contacts[c.id]} />
                        <p className="mt-1.5 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[13px] leading-5 text-body">
                          {pick(d.role || c.body || "", d.role_zh)}
                          {talked && (
                            <span className="rounded-md border border-hairline px-1.5 text-[11px] leading-4 text-body">
                              {t("contacts.talked")}
                            </span>
                          )}
                        </p>
                        {/* phones: company, country and fit fold in here */}
                        {(where || fit != null) && (
                          <p className="mt-1 text-[13px] leading-5 text-slate-500 md:hidden">
                            {where}
                            {fit != null && (
                              <span className="ml-1.5">
                                <Fit value={fit} compact />
                              </span>
                            )}
                          </p>
                        )}
                        {open && (
                          <p className="mt-1 hidden text-[13px] leading-5 text-slate-500 xl:block" data-testid="contact-row-compact">
                            {where}
                            {fit != null && (
                              <span className="ml-1.5">
                                <Fit value={fit} compact />
                              </span>
                            )}
                          </p>
                        )}
                      </td>
                      <td className={`${TD} ${col} text-body`}>
                        {company ? (
                          company.data?.website ? (
                            <a
                              href={company.data.website}
                              target="_blank"
                              rel="noreferrer"
                              className="text-ink underline decoration-slate-300 underline-offset-4 hover:decoration-ink"
                            >
                              {company.title}
                            </a>
                          ) : (
                            company.title
                          )
                        ) : (
                          <span className="text-slate-400">–</span>
                        )}
                      </td>
                      <td className={`${TD} ${col} whitespace-nowrap text-body`}>{countryName(country?.title) || "–"}</td>
                      <td className={`${TD} ${col}`}>{fit != null ? <Fit value={fit} /> : <span className="text-slate-400">–</span>}</td>
                      <td className={`${TD} ${col} space-y-1 text-[13px] text-body`}>
                        {d.email && (
                          <p className="flex items-center gap-1.5 break-all">
                            <Mail className="h-3.5 w-3.5 shrink-0 text-slate-400" strokeWidth={1.75} /> {d.email}
                          </p>
                        )}
                        {d.phone && (
                          <p className="flex items-center gap-1.5 whitespace-nowrap">
                            <Phone className="h-3.5 w-3.5 shrink-0 text-slate-400" strokeWidth={1.75} /> {d.phone}
                          </p>
                        )}
                        {!d.email && !d.phone && <span className="text-slate-400">–</span>}
                      </td>
                      <td className={`${TD} text-right ${open ? "xl:hidden" : ""}`}>
                        <Button
                          size="sm"
                          variant="outline"
                          className="h-8 rounded-lg border-hairline bg-white px-3 text-[13px] text-ink shadow-none hover:bg-canvas"
                          onClick={(e) => {
                            e.stopPropagation();
                            setBriefFor(c.id);
                          }}
                          data-testid="contact-brief"
                        >
                          <FileText className="h-3.5 w-3.5 text-body" strokeWidth={1.75} /> {t("contacts.briefMe")}
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
      <BriefingModal contactId={briefFor} onClose={() => setBriefFor(null)} />
      {open && rows.find((r) => r.c.id === open) && (
        <ContactPanel
          row={rows.find((r) => r.c.id === open)}
          startCall={startCall}
          onClose={() => {
            setOpen(null);
            setStartCall(null);
          }}
          onChanged={loadSummary}
        />
      )}
    </div>
  );
}
