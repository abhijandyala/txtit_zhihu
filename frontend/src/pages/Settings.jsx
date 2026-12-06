import { useEffect, useState } from "react";
import { Loader2, Save } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Textarea } from "../components/ui/textarea";
import { api, errMsg } from "../lib/api";
import BriefingEmailCard from "../components/BriefingEmailCard";
import DemoResetCard from "../components/DemoResetCard";
import { useT } from "../i18n";
import LoadError from "../components/LoadError";

const ZONES = [
  "Asia/Shanghai", "Asia/Hong_Kong", "Asia/Singapore", "Asia/Tokyo", "Europe/Madrid", "Europe/London",
  "Europe/Berlin", "Asia/Dubai", "America/New_York", "America/Los_Angeles", "America/Sao_Paulo", "UTC",
];

// Lists are edited as one item per line (products, strengths) or comma-separated (countries, languages).
const toForm = (p) => ({
  ...p,
  products: p.products.join("\n"),
  strengths: p.strengths.join("\n"),
  target_countries: p.target_countries.join(", "),
  languages: p.languages.join(", "),
});

const Field = ({ id, label, hint, children }) => (
  <div className="space-y-1.5">
    <Label htmlFor={id}>{label}</Label>
    {children}
    {hint && <p className="text-xs text-slate-500">{hint}</p>}
  </div>
);

export default function Settings() {
  const { t, lang, zone } = useT();
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const [loadErr, setLoadErr] = useState(null);
  const loadProfile = () => {
    setLoadErr(null);
    api
      .get("/profile")
      .then(({ data }) => setForm(toForm(data)))
      .catch((e) => setLoadErr(errMsg(e)));
  };
  useEffect(loadProfile, []); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      // the server splits the lists; the app language is whatever is chosen now (it may have changed since loading)
      const { data } = await api.put("/profile", { ...form, ui_language: lang });
      setForm(toForm(data));
      toast.success(t("settings.saved"));
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setSaving(false);
    }
  };

  if (loadErr && !form) return <LoadError error={loadErr} onRetry={loadProfile} />;
  if (!form)
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      </div>
    );

  return (
    <div className="mx-auto max-w-3xl px-8 py-10" data-testid="page-settings">
      <h1 className="font-display text-3xl font-bold text-slate-900">
        {t("settings.title")}
      </h1>
      <p className="mt-2 text-slate-600">{t("settings.intro")}</p>

      <form onSubmit={save} className="mt-8 space-y-5 rounded-2xl border border-slate-200 bg-white p-6" data-testid="profile-form">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field id="p-name" label={t("settings.companyName")}>
            <Input id="p-name" required value={form.company_name} onChange={set("company_name")} placeholder="Shenzhen Brightway Lighting" />
          </Field>
          <Field id="p-zh" label={t("settings.companyNameZh")}>
            <Input id="p-zh" value={form.company_name_zh} onChange={set("company_name_zh")} placeholder="深圳明途照明" />
          </Field>
          <Field id="p-city" label={t("settings.city")}>
            <Input id="p-city" value={form.city} onChange={set("city")} placeholder="Shenzhen, China" />
          </Field>
        </div>
        <Field id="p-products" label={t("settings.products")} hint={t("settings.productsHint")}>
          <Textarea id="p-products" rows={4} value={form.products} onChange={set("products")} />
        </Field>
        <Field id="p-strengths" label={t("settings.strengths")} hint={t("settings.strengthsHint")}>
          <Textarea id="p-strengths" rows={4} value={form.strengths} onChange={set("strengths")} />
        </Field>
        <Field id="p-buyers" label={t("settings.idealBuyers")}>
          <Textarea id="p-buyers" rows={3} value={form.ideal_buyers} onChange={set("ideal_buyers")} placeholder={t("settings.idealBuyersPh")} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-countries" label={t("settings.countries")} hint={t("settings.countriesHint")}>
            <Input id="p-countries" value={form.target_countries} onChange={set("target_countries")} placeholder={t("settings.countriesPh")} />
          </Field>
          <Field id="p-langs" label={t("settings.languages")} hint={t("settings.countriesHint")}>
            <Input id="p-langs" value={form.languages} onChange={set("languages")} placeholder={t("settings.languagesPh")} />
          </Field>
        </div>
        <div className="border-t border-slate-100 pt-5">
          <h2 className="font-display text-lg font-semibold text-slate-900">{t("settings.callsEmails")}</h2>
          <p className="text-sm text-slate-500">{t("settings.callsEmailsHint")}</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-sender" label={t("settings.signAs")} hint={t("settings.signAsHint")}>
            <Input id="p-sender" value={form.sender_name} onChange={set("sender_name")} placeholder="Li Wei, Shenzhen Brightway Lighting" />
          </Field>
          <Field id="p-tz" label={t("settings.timezone")} hint={zone(form.timezone) !== form.timezone ? zone(form.timezone) : ""}>
            <Input id="p-tz" list="tz-list" required value={form.timezone} onChange={set("timezone")} placeholder="Asia/Shanghai" />
            <datalist id="tz-list">
              {ZONES.map((z) => (
                <option key={z} value={z} />
              ))}
            </datalist>
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-start" label={t("settings.availFrom")}>
            <Input id="p-start" type="time" required value={form.work_start} onChange={set("work_start")} />
          </Field>
          <Field id="p-end" label={t("settings.until")} hint={t("settings.untilHint")}>
            <Input id="p-end" type="time" required value={form.work_end} onChange={set("work_end")} />
          </Field>
        </div>
        <div className="flex justify-end">
          <Button type="submit" disabled={saving} data-testid="profile-save" className="bg-slate-900 text-white hover:bg-slate-800">
            {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />} {t("settings.save")}
          </Button>
        </div>
      </form>
      <BriefingEmailCard
        ownerEmail={form.owner_email}
        onPatch={async (patch) => {
          // save just these fields on top of the saved profile, and keep the form in step
          const { data: current } = await api.get("/profile");
          await api.put("/profile", { ...current, ...patch });
          setForm((f) => ({ ...f, ...patch }));
        }}
      />
      <DemoResetCard />
    </div>
  );
}
