import { useEffect, useRef, useState } from "react";
import { AudioLines, Check } from "lucide-react";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { api, errMsg } from "../../lib/api";
import { useDebouncedSave } from "../../lib/useDebouncedSave";
import { StepCard, PrimaryButton, GhostButton } from "./Shell";
import { FieldError } from "./StepDetails";

const NAME_RE = /^[A-Za-z][A-Za-z '\-.]{0,29}$/;

export const StepVoice = ({ business, voices, onBusiness, onSaveState, onBack, onNext }) => {
  const [voice, setVoice] = useState(business.voice_preset_id);
  const [name, setName] = useState(business.assistant_name);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const dirty = useRef(false);
  const { schedule, flush, cancel } = useDebouncedSave(async (payload) => {
    try {
      const { data } = await api.put("/business/voice", payload);
      onBusiness(data);
      onSaveState("saved");
    } catch (e) {
      onSaveState("error");
      setError(errMsg(e));
      throw e;
    }
  }, 500);

  useEffect(() => {
    if (!dirty.current) return;
    if (!NAME_RE.test(name.trim())) {
      cancel();
      setError("Use letters only for the name, like Ava");
      return;
    }
    setError(null);
    onSaveState("saving");
    schedule({ voice_preset_id: voice, assistant_name: name.trim() });
  }, [voice, name]); // eslint-disable-line react-hooks/exhaustive-deps

  const pick = (id) => { dirty.current = true; setVoice(id); };
  const next = async () => {
    setBusy(true);
    try {
      await flush();
      onNext();
    } catch {
      setBusy(false);
    }
  };
  const shownName = name.trim() || "your assistant";

  return (
    <StepCard testId="step-voice" eyebrow="Step 4" title="Pick a voice and a name"
      subtitle="This is how your assistant will sound and introduce itself on calls."
      footer={<><GhostButton onClick={onBack} data-testid="voice-back-button">Back</GhostButton>
        <PrimaryButton onClick={next} loading={busy} disabled={!!error} data-testid="voice-continue-button">Continue</PrimaryButton></>}>
      <div className="max-w-sm">
        <Label htmlFor="assistant_name" className="text-sm font-semibold text-slate-800">Assistant name</Label>
        <Input id="assistant_name" data-testid="input-assistant-name" value={name} maxLength={30}
          onChange={(e) => { dirty.current = true; setName(e.target.value); }}
          className={`mt-1.5 h-11 rounded-xl bg-white text-base ${error ? "border-red-400" : "border-slate-300"}`} />
        <FieldError id="error-assistant-name">{error}</FieldError>
      </div>
      <p className="mt-7 text-sm font-semibold text-slate-800">Voice</p>
      <div role="radiogroup" className="mt-2 grid gap-3 sm:grid-cols-2">
        {voices.map((v) => {
          const active = v.id === voice;
          return (
            <button key={v.id} type="button" role="radio" aria-checked={active} data-testid={`voice-option-${v.id}`} onClick={() => pick(v.id)}
              className={`lift relative rounded-2xl border p-4 text-left ${active ? "border-teal-600 bg-teal-50/60 ring-1 ring-teal-600" : "border-slate-200 bg-white hover:border-slate-400"}`}>
              <div className="flex items-center justify-between">
                <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${active ? "bg-teal-600 text-white" : "bg-slate-100 text-slate-500"}`}><AudioLines className="h-4 w-4" /></span>
                {active && <Check data-testid="voice-selected-check" className="h-4 w-4 text-teal-700" strokeWidth={3} />}
              </div>
              <p className="mt-3 font-semibold text-slate-900">{v.label}</p>
              <p className="mt-0.5 text-sm text-slate-500">{v.description}</p>
            </button>
          );
        })}
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
        <span data-testid="voice-greeting-preview">"Hi, this is {shownName} from {business.business_name || "your shop"}."</span>
        <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">Voice samples coming soon</span>
      </div>
    </StepCard>
  );
};
