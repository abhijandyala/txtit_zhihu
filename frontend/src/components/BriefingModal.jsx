import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import { api, errMsg } from "../lib/api";
import { KIND, swatchStyle } from "./playbook/theme";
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
      <DialogContent className="max-w-2xl gap-0 border-hairline p-6 shadow-none sm:rounded-panel sm:p-8" data-testid="briefing-modal">
        <DialogHeader className="space-y-1.5 pr-6">
          <DialogTitle className="text-2xl font-medium leading-tight tracking-[-0.02em] text-ink">{t("contacts.briefing.title")}</DialogTitle>
          <DialogDescription className="text-[15px] text-body">
            {b ? [b.contact.name, b.company, country(b.country)].filter(Boolean).join(" · ") : t("contacts.briefing.fallback")}
          </DialogDescription>
        </DialogHeader>
        {state.loading && <Loader2 className="mx-auto my-8 h-5 w-5 animate-spin text-body" />}
        {state.error && <p className="mt-5 text-sm text-red-600">{state.error}</p>}
        {b && (
          <div className="mt-5" data-testid="briefing-lessons">
            <div className="max-h-[60vh] overflow-y-auto border-t border-hairline">
              {b.lessons.length === 0 && <p className="py-4 text-sm text-body">{b.text}</p>}
              <ul className="divide-y divide-hairline">
                {b.lessons.map((l) => (
                  <li key={l.id} className="flex items-start gap-3 py-3.5">
                    <span className="mt-[7px] h-2.5 w-2.5 shrink-0 rounded-full" style={swatchStyle(l.type)} />
                    <div className="min-w-0">
                      <p className="break-words text-[15px] leading-relaxed text-ink">{l.text}</p>
                      <p className="mt-0.5 text-[13px] text-body">
                        {pick(KIND[l.type].label, KIND[l.type].zh)} · {t(`contacts.scope.${l.scope}`)}
                        {l.strength > 1 && t("contacts.briefing.confirmed", { n: l.strength })}
                        {l.source === "zhihu" && t("contacts.briefing.fromZhihu")}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
            <Link to="/playbook" className="mt-4 inline-block text-sm text-ink underline decoration-hairline underline-offset-4 transition-colors hover:decoration-ink">
              {t("contacts.briefing.seeLessons")}
            </Link>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
