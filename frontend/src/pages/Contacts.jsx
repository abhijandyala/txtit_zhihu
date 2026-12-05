import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2, Mail, Phone, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import BriefingModal from "../components/BriefingModal";
import ContactPanel from "../components/outreach/ContactPanel";
import { api, errMsg } from "../lib/api";

const LABELS = {
  interested: "Interested", wants_call: "Wants a call", proposes_time: "Proposed a time", question: "Asked a question",
  not_now: "Not now", stop: "Said stop", out_of_office: "Out of office", other: "Replied",
};

// Where the conversation stands, in a few words.
function OutreachLabel({ s }) {
  if (!s) return null;
  let text = "";
  if (s.meeting === "invited") text = "Call booked";
  else if (s.meeting === "pending") text = "Call time agreed: send invite";
  else if (s.last.direction === "in") text = LABELS[s.last.intent] || "Replied";
  else if (s.last.status === "sent") text = "Emailed, waiting";
  else if (s.drafts) text = "Draft ready";
  return text ? <p className="text-xs text-teal-700">{text}</p> : null;
}

// Everyone in the playbook you could contact, with their company, country and how to reach them.
export default function Contacts() {
  const [graph, setGraph] = useState(null);
  const [briefFor, setBriefFor] = useState(null);
  const [open, setOpen] = useState(null); // contact id with the panel open
  const [summary, setSummary] = useState({ contacts: {} });

  const loadSummary = () =>
    api.get("/outreach/summary").then(({ data }) => setSummary(data)).catch(() => {});

  useEffect(() => {
    api
      .get("/playbook/graph")
      .then(({ data }) => setGraph(data))
      .catch((e) => {
        toast.error(errMsg(e));
        setGraph({ nodes: [], links: [] });
      });
    loadSummary();
  }, []);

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
            Contacts <span className="text-xl font-medium text-slate-400">联系人</span>
          </h1>
          <p className="mt-1 text-slate-600">People and companies in your playbook, best fit first.</p>
        </div>
        <Link to="/discover" className="text-sm text-teal-700 hover:underline">
          Find more in Discover →
        </Link>
      </div>

      {rows.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          No contacts yet. Find companies in <Link to="/discover" className="text-teal-700 hover:underline">Discover</Link> and save them.
        </div>
      ) : (
        <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <table className="w-full text-sm" data-testid="contacts-table">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Contact</th>
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">Country</th>
                <th className="px-4 py-3">Fit</th>
                <th className="px-4 py-3">Reach them</th>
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
                        {summary.contacts[c.id]?.needs_reply && <span className="h-2 w-2 rounded-full bg-teal-600" title="New reply" data-testid="reply-dot" />}
                        {c.title}
                      </p>
                      <OutreachLabel s={summary.contacts[c.id]} />
                      <p className="text-xs text-slate-500">
                        {d.role || c.body || ""}
                        {talked && <span className="ml-1 rounded bg-teal-50 px-1.5 text-teal-700">talked</span>}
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
                    <td className="px-4 py-3 text-slate-700">{country?.title || "—"}</td>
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
                        <Sparkles className="mr-1.5 h-3.5 w-3.5" /> Brief me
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
        <ContactPanel row={rows.find((r) => r.c.id === open)} onClose={() => setOpen(null)} onChanged={loadSummary} />
      )}
    </div>
  );
}
