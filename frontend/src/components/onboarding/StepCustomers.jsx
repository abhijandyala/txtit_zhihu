import { useRef, useState } from "react";
import { Download, FileSpreadsheet, CheckCircle2, AlertCircle, ShieldAlert, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../ui/table";
import { api, API, errMsg } from "../../lib/api";
import { StepCard, PrimaryButton, GhostButton } from "./Shell";

const TYPE_LABEL = { past_customer: "Past customer", open_quote: "Open quote" };

const Preview = ({ rows }) => (
  <div className="mt-4 overflow-x-auto rounded-xl border border-slate-200">
    <Table data-testid="csv-preview-table">
      <TableHeader>
        <TableRow className="bg-slate-50">
          {["Name", "Phone", "Email", "Type"].map((h) => <TableHead key={h} className="text-xs font-semibold uppercase tracking-wider text-slate-500">{h}</TableHead>)}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((r, i) => (
          <TableRow key={r.contact_id || i} data-testid={`csv-preview-row-${i}`}>
            <TableCell className="whitespace-nowrap font-medium text-slate-800">{r.name || "—"}</TableCell>
            <TableCell className="whitespace-nowrap text-slate-600">{r.phone || "—"}</TableCell>
            <TableCell className="whitespace-nowrap text-slate-600">{r.email || "—"}</TableCell>
            <TableCell className="whitespace-nowrap">
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">{TYPE_LABEL[r.type]}</span>
              {r.auto_sorted && <span data-testid={`csv-preview-autosorted-${i}`} className="ml-1.5 rounded-full border border-teal-200 bg-teal-50 px-2 py-0.5 text-[11px] font-medium text-teal-800">auto-sorted</span>}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  </div>
);

const Flagged = ({ rows, keeping, onKeep }) => (
  <div data-testid="csv-flagged" className="mt-5 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
    <p data-testid="csv-flagged-count" className="flex items-center gap-2 text-sm font-semibold text-slate-800">
      <ShieldAlert className="h-4 w-4 text-amber-600" /> {rows.length} rows flagged as junk
    </p>
    <p className="mt-1 text-xs text-slate-500">These look like test or fake entries, so we left them out. Tap Keep if one is real.</p>
    <ul className="mt-3 space-y-2">
      {rows.map((f) => (
        <li key={f.flag_id} data-testid={`csv-flagged-row-${f.flag_id}`} className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white px-3 py-2">
          <div className="min-w-0 flex-1 text-sm">
            <p className="truncate font-medium text-slate-800">{f.name || "No name"}</p>
            <p className="truncate text-xs text-slate-500">{[f.phone, f.email].filter(Boolean).join(" · ")}</p>
          </div>
          <button type="button" onClick={() => onKeep(f.flag_id)} disabled={!!keeping} data-testid={`csv-flagged-keep-${f.flag_id}`}
            className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 transition-colors hover:border-slate-500">
            {keeping === f.flag_id && <Loader2 className="h-3 w-3 animate-spin" />} Keep
          </button>
        </li>
      ))}
    </ul>
  </div>
);

export const StepCustomers = ({ contacts, onContacts, onBack, onSkip, onNext }) => {
  const input = useRef(null);
  const [busy, setBusy] = useState(false);
  const [keeping, setKeeping] = useState(null);
  const [error, setError] = useState(null);
  const last = contacts.last_import;
  const result = last ? { imported: last.imported, skipped: last.skipped, filename: last.filename, autoSorting: last.auto_sorting } : null;
  const flagged = contacts.flagged || [];

  const keep = async (flagId) => {
    setKeeping(flagId);
    try {
      const { data } = await api.post(`/contacts/flagged/${flagId}/keep`);
      onContacts(data.contacts);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setKeeping(null);
    }
  };

  const upload = async (file) => {
    if (!file) return;
    setBusy(true);
    setError(null);
    const body = new FormData();
    body.append("file", file);
    try {
      const { data } = await api.post("/contacts/import", body);
      onContacts({ count: data.imported, preview: data.preview, flagged: data.flagged_rows, last_import: data });
    } catch (e) {
      setError(errMsg(e, "We couldn't read this file. Download the sample CSV to see the format."));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  return (
    <StepCard testId="step-customers" eyebrow="Step 3 · Optional" title="Add your customer list"
      subtitle="Past customers and open quotes your assistant can follow up with later. A CSV from your spreadsheet or invoicing app works."
      footer={<><GhostButton onClick={onBack} data-testid="customers-back-button">Back</GhostButton>
        <div className="flex flex-col-reverse gap-3 sm:flex-row">
          <GhostButton onClick={onSkip} data-testid="customers-skip-button">Skip for now</GhostButton>
          <PrimaryButton onClick={onNext} disabled={!contacts.count} data-testid="customers-continue-button">Continue</PrimaryButton>
        </div></>}>
      <div className="flex flex-col gap-3 sm:flex-row">
        <PrimaryButton onClick={() => input.current?.click()} loading={busy} data-testid="csv-upload-button">
          <FileSpreadsheet className="mr-2 h-4 w-4" /> {contacts.count ? "Upload a different CSV" : "Upload customer CSV"}
        </PrimaryButton>
        <a href={`${API}/contacts/sample.csv`} download="sample-customers.csv" data-testid="csv-sample-download"
          className="lift inline-flex h-11 items-center justify-center rounded-full border border-slate-300 bg-white px-6 text-sm font-semibold text-slate-700 hover:border-slate-400">
          <Download className="mr-2 h-4 w-4" /> Download sample CSV
        </a>
        <input ref={input} type="file" accept=".csv,text/csv" className="hidden" data-testid="csv-file-input" onChange={(e) => upload(e.target.files?.[0])} />
      </div>
      <p className="mt-3 text-xs text-slate-500">Columns: name, phone, email, type (past_customer or open_quote), notes. Rows with no phone and no email are skipped. If type is blank, we sort it for you and flag rows that look like junk.</p>
      {error && (
        <div data-testid="csv-error" className="mt-5 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> {error}
        </div>
      )}
      {result && !error && (
        <div className="mt-5 rise">
          <div data-testid="csv-result" className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3">
            <span data-testid="csv-imported-count" className="flex items-center gap-2 text-sm font-semibold text-emerald-800">
              <CheckCircle2 className="h-4 w-4" /> Imported {result.imported} customers
            </span>
            {result.skipped > 0 && <span data-testid="csv-skipped-count" className="text-sm text-amber-700">{result.skipped} rows skipped</span>}
          </div>
          {result.autoSorting === "unavailable" && (
            <div data-testid="csv-autosort-unavailable" className="mt-3 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
              <AlertCircle className="h-4 w-4 shrink-0" /> Auto-sorting unavailable, imported as-is
            </div>
          )}
          {contacts.preview.length > 0 && <Preview rows={contacts.preview.slice(0, 5)} />}
          {flagged.length > 0 && <Flagged rows={flagged} keeping={keeping} onKeep={keep} />}
        </div>
      )}
    </StepCard>
  );
};
