import { useRef, useState } from "react";
import { UploadCloud, FileText, Image as ImageIcon, Trash2, Download, Loader2, AlertCircle } from "lucide-react";
import { toast } from "sonner";
import { api, API, errMsg, formatBytes } from "../../lib/api";
import { StepCard, PrimaryButton, GhostButton } from "./Shell";

const EXTS = ["pdf", "png", "jpg", "jpeg", "webp", "heic", "docx", "txt"];
const ACCEPT = EXTS.map((e) => `.${e}`).join(",");
const MAX_BYTES = 15 * 1024 * 1024;
const MAX_FILES = 10;
const UNSUPPORTED = "This file type or size isn't supported";

const extOf = (name) => (name.includes(".") ? name.split(".").pop().toLowerCase() : "");

const FileRow = ({ f, onRemove, removing }) => {
  const Icon = ["png", "jpg", "jpeg", "webp", "heic"].includes(f.extension) ? ImageIcon : FileText;
  return (
    <li data-testid={`file-item-${f.file_id}`} className="rise flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-3 py-2.5">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-teal-700"><Icon className="h-4 w-4" /></span>
      <div className="min-w-0 flex-1">
        <p data-testid="file-item-name" className="truncate text-sm font-medium text-slate-800">{f.original_filename}</p>
        <p className="text-xs text-slate-500">{f.extension.toUpperCase()} · {formatBytes(f.size)}</p>
      </div>
      <a href={`${API}/files/${f.file_id}/download`} data-testid={`file-download-${f.file_id}`} aria-label="Download"
        className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"><Download className="h-4 w-4" /></a>
      <button type="button" onClick={() => onRemove(f)} disabled={removing} data-testid={`file-remove-${f.file_id}`} aria-label={`Remove ${f.original_filename}`}
        className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600">
        {removing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
      </button>
    </li>
  );
};

export const StepFiles = ({ files, onFiles, onBack, onNext }) => {
  const input = useRef(null);
  const [drag, setDrag] = useState(false);
  const [uploading, setUploading] = useState(null);
  const [errors, setErrors] = useState([]);
  const [removing, setRemoving] = useState(null);

  const handle = async (list) => {
    const picked = Array.from(list || []);
    const errs = [];
    let current = [...files];
    for (const file of picked) {
      if (!EXTS.includes(extOf(file.name)) || file.size > MAX_BYTES || file.size === 0) {
        errs.push({ name: file.name, message: UNSUPPORTED });
        continue;
      }
      if (current.length >= MAX_FILES) {
        errs.push({ name: file.name, message: "You can upload up to 10 files. Remove one to add another." });
        continue;
      }
      setUploading({ name: file.name, pct: 0 });
      const body = new FormData();
      body.append("file", file);
      try {
        const { data } = await api.post("/files", body, {
          onUploadProgress: (e) => e.total && setUploading({ name: file.name, pct: Math.round((e.loaded / e.total) * 100) }),
        });
        current = [...current, data];
        onFiles(current);
      } catch (e) {
        const msg = e?.response?.status === 413 ? UNSUPPORTED : errMsg(e, "Upload failed. Please try again.");
        errs.push({ name: file.name, message: msg });
      }
    }
    setUploading(null);
    setErrors(errs);
    if (input.current) input.current.value = "";
  };

  const remove = async (f) => {
    setRemoving(f.file_id);
    try {
      await api.delete(`/files/${f.file_id}`);
      onFiles(files.filter((x) => x.file_id !== f.file_id));
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setRemoving(null);
    }
  };

  return (
    <StepCard testId="step-files" eyebrow="Step 2" title="Upload your business files"
      subtitle="Price list, brochure, warranty sheet, service menu. A phone photo of a paper price sheet works too."
      footer={<><GhostButton onClick={onBack} data-testid="files-back-button">Back</GhostButton>
        <PrimaryButton onClick={onNext} disabled={!!uploading} data-testid="files-continue-button">{files.length ? "Continue" : "Continue without files"}</PrimaryButton></>}>
      <div
        data-testid="file-upload-zone" role="button" tabIndex={0}
        onClick={() => input.current?.click()} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); handle(e.dataTransfer.files); }}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-4 py-10 text-center transition-colors duration-150 ${
          drag ? "border-teal-500 bg-teal-50" : "border-slate-300 bg-slate-50/70 hover:border-slate-400"}`}>
        <UploadCloud className="h-8 w-8 text-teal-700" />
        <p className="mt-3 text-sm font-semibold text-slate-800">Drop files here or tap to choose</p>
        <p className="mt-1 text-xs text-slate-500">PDF, PNG, JPG, WEBP, HEIC, DOCX, TXT · up to 15 MB each · {files.length}/{MAX_FILES} files</p>
        <input ref={input} type="file" multiple accept={ACCEPT} className="hidden" data-testid="file-input" onChange={(e) => handle(e.target.files)} />
      </div>
      {uploading && (
        <div data-testid="file-uploading" className="mt-4 rounded-xl border border-slate-200 p-3">
          <p className="truncate text-sm text-slate-700">Uploading {uploading.name}</p>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full bg-teal-600 transition-[width]" style={{ width: `${uploading.pct}%` }} /></div>
        </div>
      )}
      {errors.length > 0 && (
        <ul data-testid="file-upload-errors" className="mt-4 space-y-2">
          {errors.map((e, i) => (
            <li key={i} data-testid={`file-error-${i}`} className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /><span className="min-w-0 break-words"><strong className="font-semibold">{e.name}:</strong> {e.message}</span>
            </li>
          ))}
        </ul>
      )}
      <ul data-testid="file-list" className="mt-5 space-y-2">
        {files.map((f) => <FileRow key={f.file_id} f={f} onRemove={remove} removing={removing === f.file_id} />)}
      </ul>
    </StepCard>
  );
};
