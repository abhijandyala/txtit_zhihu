import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Loader2, Mail, Phone, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import BriefingModal from "../components/BriefingModal";
import ContactPanel from "../components/outreach/ContactPanel";
import { api, errMsg } from "../lib/api";
import { useT } from "../i18n";
import LoadError from "../components/LoadError";

// Where the conversation stands, in a few words.
function OutreachLabel({ s }) {
  const { t, country: countryName } = useT();
  if (!s) return null;
  let text = "";
  if (s.meeting === "invited") text = t("contacts.status.booked");
  else if (s.meeting === "pending") text = t("contacts.status.agreed");
  else if (s.last.direction === "in") text = s.last.intent ? t(`contacts.intent.${s.last.intent}`) : t("contacts.status.replied");
  else if (s.last.status === "sent") text = t("contacts.status.waiting");
  else if (s.drafts) text = t("contacts.status.draft");
  return text ? <p className="text-xs text-teal-700">{text}</p> : null;
}

// Everyone in the playbook you could contact, with their company, country and how to reach them.
export default function Contacts() {
  const { t, pick, person, country: countryName } = useT();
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

  return (
    <div className="mx-auto max-w-5xl px-8 py-10" data-testid="page-contacts">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="font-display text-3xl font-bold text-slate-900">
            {t("contacts.title")}
          </h1>
          <p className="mt-1 text-slate-600">{t("contacts.subtitle")}</p>
        </div>
        <Link to="/discover" className="text-sm text-teal-700 hover:underline">
          {t("contacts.findMore")}
        </Link>
      </div>

      {rows.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          {t("contacts.emptyPre")} <Link to="/discover" className="text-teal-700 hover:underline">{t("contacts.emptyLink")}</Link> {t("contacts.emptyPost")}
        </div>
      ) : (
        <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <table className="w-full text-sm" data-testid="contacts-table">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">{t("contacts.col.contact")}</th>
                <th className="px-4 py-3">{t("contacts.col.company")}</th>
                <th className="px-4 py-3">{t("contacts.col.country")}</th>
                <th className="px-4 py-3">{t("contacts.col.fit")}</th>
                <th className="px-4 py-3">{t("contacts.col.reach")}</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map(({ c, company, country, talked }) => {
                const d = c.data || {};
                const fit = company?.data?.fit_score;
                return (
                  <tr key={c.id} data-testid="contact-row" className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(c.id)}>
                    <td className="px-4 py-3">
                      <p className="flex items-center gap-1.5 font-medium text-slate-900">
                        {summary.contacts[c.id]?.needs_reply && <span className="h-2 w-2 rounded-full bg-teal-600" title={t("contacts.newReply")} data-testid="reply-dot" />}
                        {person(c.title)}
                        {((d.email && (summary.blocked || []).includes(d.email.trim().toLowerCase())) ||
                          (d.phone && (summary.blocked || []).includes("tel:" + d.phone.replace(/[^\d+]/g, "")))) && (
                          <span className="rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700" data-testid="dnc-row-chip">{t("contacts.dncChip")}</span>
                        )}
                      </p>
                      <OutreachLabel s={summary.contacts[c.id]} />
                      <p className="text-xs text-slate-500">
                        {pick(d.role || c.body || "", d.role_zh)}
                        {talked && <span className="ml-1 rounded bg-teal-50 px-1.5 text-teal-700">{t("contacts.talked")}</span>}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      {company ? (
                        company.data?.website ? (
                          <a href={company.data.website} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                            {company.title}
                          </a>
                        ) : (
                          company.title
                        )
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-700">{countryName(country?.title) || "—"}</td>
                    <td className="px-4 py-3">{fit != null ? <span className="font-semibold text-teal-700">{fit}</span> : <span className="text-slate-400">—</span>}</td>
                    <td className="space-y-0.5 px-4 py-3 text-slate-700">
                      {d.email && (
                        <p className="flex items-center gap-1.5">
                          <Mail className="h-3.5 w-3.5 text-slate-400" /> {d.email}
                        </p>
                      )}
                      {d.phone && (
                        <p className="flex items-center gap-1.5">
                          <Phone className="h-3.5 w-3.5 text-slate-400" /> {d.phone}
                        </p>
                      )}
                      {!d.email && !d.phone && <span className="text-slate-400">—</span>}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={(e) => {
                          e.stopPropagation();
                          setBriefFor(c.id);
                        }}
                        data-testid="contact-brief"
                      >
                        <Sparkles className="mr-1.5 h-3.5 w-3.5" /> {t("contacts.briefMe")}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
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
