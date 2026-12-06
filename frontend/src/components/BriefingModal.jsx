import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { api, errMsg } from "../lib/api";
import { KIND } from "./playbook/theme";
import { useT } from "../i18n";

// The briefing for one saved contact: what the playbook already knows, closest first.
export default function BriefingModal({ contactId, goal = "", onClose }) {
  const { t, pick, country } = useT();
  const [state, setState] = useState({ loading: true });

  useEffect(() => {
    if (!contactId) return;
    let live = true;
    setState({ loading: true });
    api
      .get("/playbook/briefing", { params: { contact_id: contactId, goal } })
      .then(({ data }) => live && setState({ data }))
      .catch((e) => live && setState({ error: errMsg(e) }));
    return () => {
      live = false;
    };
  }, [contactId, goal]);

  const b = state.data;
  return (
    <Dialog open={!!contactId} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl" data-testid="briefing-modal">
        <DialogHeader>
          <DialogTitle>{t("contacts.briefing.title")}</DialogTitle>
          <DialogDescription>
            {b ? [b.contact.name, b.company, country(b.country)].filter(Boolean).join(" · ") : t("contacts.briefing.fallback")}
          </DialogDescription>
        </DialogHeader>
        {state.loading && <Loader2 className="mx-auto my-6 h-5 w-5 animate-spin text-slate-400" />}
        {state.error && <p className="text-sm text-red-600">{state.error}</p>}
        {b && (
          <div className="max-h-[60vh] space-y-3 overflow-y-auto" data-testid="briefing-lessons">
            {b.lessons.length === 0 && <p className="text-sm text-slate-500">{b.text}</p>}
            {b.lessons.map((l) => (
              <div key={l.id} className="flex items-start gap-2 text-sm">
                <span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: KIND[l.type].color }} />
                <div>
                  <p className="text-slate-800">{l.text}</p>
                  <p className="text-xs text-slate-500">
                    {pick(KIND[l.type].label, KIND[l.type].zh)} · {t(`contacts.scope.${l.scope}`)}
                    {l.strength > 1 && t("contacts.briefing.confirmed", { n: l.strength })}
                    {l.source === "zhihu" && t("contacts.briefing.fromZhihu")}
                  </p>
                </div>
              </div>
            ))}
            <Link to="/playbook" className="inline-block text-sm text-teal-700 hover:underline">
              {t("contacts.briefing.seeLessons")}
            </Link>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
