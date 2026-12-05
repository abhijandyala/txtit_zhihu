import { useEffect, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { api } from "../../lib/api";
import { isValidPhone, isValidWebsite, PHONE_ERROR, WEBSITE_ERROR } from "../../lib/validation";
import { useDebouncedSave } from "../../lib/useDebouncedSave";
import { StepCard, PrimaryButton } from "./Shell";

const FIELDS = [
  { key: "owner_name", label: "Your name", placeholder: "Mike Russo", autoComplete: "name" },
  { key: "business_name", label: "Business name", placeholder: "Mike's Plumbing", autoComplete: "organization" },
  { key: "cell_phone", label: "Cell phone", placeholder: "(408) 555-0142", type: "tel", autoComplete: "tel", hint: "Only for your account. Customers won't see it." },
  { key: "website", label: "Company website", placeholder: "mikesplumbing.com", autoComplete: "url", hint: "No need to type https://" },
];

const validate = (f) => {
  const e = {};
  if (!f.owner_name.trim()) e.owner_name = "Enter your name";
  if (!f.business_name.trim()) e.business_name = "Enter your business name";
  if (!isValidPhone(f.cell_phone)) e.cell_phone = PHONE_ERROR;
  if (!isValidWebsite(f.website)) e.website = WEBSITE_ERROR;
  return e;
};

export const FieldError = ({ id, children }) =>
  children ? (
    <p data-testid={id} className="mt-1.5 flex items-center gap-1 text-xs font-medium text-red-600">
      <AlertCircle className="h-3.5 w-3.5" /> {children}
    </p>
  ) : null;

export const StepDetails = ({ business, onBusiness, onSaveState, onNext }) => {
  const [form, setForm] = useState(() => Object.fromEntries(FIELDS.map(({ key }) => [key, business[key] || ""])));
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const dirty = useRef(false);
  const { schedule, cancel } = useDebouncedSave(async (payload) => {
    try {
      const { data } = await api.put("/business/details", payload);
      onBusiness(data);
      onSaveState("saved");
    } catch (e) {
      onSaveState("error");
      throw e;
    }
  }, 600);

  useEffect(() => {
    if (!dirty.current) return;
    onSaveState("saving");
    schedule({ ...form, final: false });
  }, [form]); // eslint-disable-line react-hooks/exhaustive-deps

  const change = (key, value) => {
    dirty.current = true;
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  };

  const submit = async (ev) => {
    ev.preventDefault();
    const e = validate(form);
    setErrors(e);
    if (Object.keys(e).length) return;
    setBusy(true);
    cancel();
    try {
      dirty.current = false;
      const { data } = await api.put("/business/details", { ...form, final: true });
      onBusiness(data);
      setForm(Object.fromEntries(FIELDS.map(({ key }) => [key, data[key] || ""])));
      onSaveState("saved");
      onNext();
    } catch (err) {
      setErrors(err?.response?.data?.detail?.fields || { website: "We couldn't save that. Please try again." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} noValidate data-testid="details-form">
      <StepCard testId="step-details" eyebrow="Step 1" title="Tell us about your business"
        subtitle="The basics, so your assistant knows who it works for."
        footer={<><span className="text-xs text-slate-400">You can change these later.</span>
          <PrimaryButton type="submit" loading={busy} data-testid="details-continue-button">Continue</PrimaryButton></>}>
        <div className="grid gap-5 sm:grid-cols-2">
          {FIELDS.map(({ key, label, placeholder, type, autoComplete, hint }) => (
            <div key={key}>
              <Label htmlFor={key} className="text-sm font-semibold text-slate-800">{label}</Label>
              <Input id={key} data-testid={`input-${key}`} type={type || "text"} value={form[key]} placeholder={placeholder}
                autoComplete={autoComplete} aria-invalid={!!errors[key]} onChange={(e) => change(key, e.target.value)}
                className={`mt-1.5 h-11 rounded-xl bg-white text-base ${errors[key] ? "border-red-400 focus-visible:ring-red-500" : "border-slate-300"}`} />
              {errors[key] ? <FieldError id={`error-${key}`}>{errors[key]}</FieldError>
                : hint && <p className="mt-1.5 text-xs text-slate-500">{hint}</p>}
            </div>
          ))}
        </div>
      </StepCard>
    </form>
  );
};
