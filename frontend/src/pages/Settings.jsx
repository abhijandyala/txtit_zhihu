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
import { useStrings } from "../components/landing/shared";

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

// Booked's form look: 13px labels, 8px-radius hairline inputs that focus to ink.
const FIELD = "rounded-lg border-hairline bg-white text-[15px] text-ink shadow-none placeholder:text-body/50 focus-visible:border-ink focus-visible:ring-0 md:text-[15px]";
const INPUT = `h-10 ${FIELD}`;

const Field = ({ id, label, hint, children }) => (
  <div className="min-w-0 space-y-2">
    <Label htmlFor={id} className="text-[13px] font-medium leading-none text-ink">{label}</Label>
    {children}
    {hint && <p className="text-[12px] leading-snug text-body">{hint}</p>}
  </div>
);

export default function Settings() {
  const { t, lang, zone } = useT();
  // one short line instead of the old intro paragraph (settings.intro is no longer shown)
  const s = useStrings({
    en: { profile: "Company profile", profileHint: "Discover uses this to rank buyers." },
    zh: { profile: "公司资料", profileHint: "发现页据此为你匹配买家。" },
  });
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
        <Loader2 className="h-5 w-5 animate-spin text-body" strokeWidth={1.75} />
      </div>
    );

  return (
    <div className="w-full px-4 py-8 sm:px-5 sm:py-8 lg:px-6" data-testid="page-settings">
      <h1 className="break-words text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink sm:text-[40px]">
        {t("settings.title")}
      </h1>

      {/* wide screens: the company profile on the left, email briefing and demo cards on the right */}
      <div className="mt-8 grid items-start gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <form onSubmit={save} className="space-y-6 rounded-panel border border-hairline bg-white p-6 sm:p-8" data-testid="profile-form">
        <div>
          <h2 className="text-[24px] font-medium leading-tight tracking-[-0.02em] text-ink">{s.profile}</h2>
          <p className="mt-1 text-[14px] text-body">{s.profileHint}</p>
        </div>
        <div className="grid gap-5 sm:grid-cols-3">
          <Field id="p-name" label={t("settings.companyName")}>
            <Input id="p-name" className={INPUT} required value={form.company_name} onChange={set("company_name")} placeholder="Shenzhen Brightway Lighting" />
          </Field>
          <Field id="p-zh" label={t("settings.companyNameZh")}>
            <Input id="p-zh" className={INPUT} value={form.company_name_zh} onChange={set("company_name_zh")} placeholder="深圳明途照明" />
          </Field>
          <Field id="p-city" label={t("settings.city")}>
            <Input id="p-city" className={INPUT} value={form.city} onChange={set("city")} placeholder="Shenzhen, China" />
          </Field>
        </div>
        <Field id="p-products" label={t("settings.products")} hint={t("settings.productsHint")}>
          <Textarea id="p-products" className={`min-h-0 py-2.5 leading-relaxed ${FIELD}`} rows={4} value={form.products} onChange={set("products")} />
        </Field>
        <Field id="p-strengths" label={t("settings.strengths")} hint={t("settings.strengthsHint")}>
          <Textarea id="p-strengths" className={`min-h-0 py-2.5 leading-relaxed ${FIELD}`} rows={4} value={form.strengths} onChange={set("strengths")} />
        </Field>
        <Field id="p-buyers" label={t("settings.idealBuyers")}>
          <Textarea id="p-buyers" className={`min-h-0 py-2.5 leading-relaxed ${FIELD}`} rows={3} value={form.ideal_buyers} onChange={set("ideal_buyers")} placeholder={t("settings.idealBuyersPh")} />
        </Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field id="p-countries" label={t("settings.countries")} hint={t("settings.countriesHint")}>
            <Input id="p-countries" className={INPUT} value={form.target_countries} onChange={set("target_countries")} placeholder={t("settings.countriesPh")} />
          </Field>
          <Field id="p-langs" label={t("settings.languages")} hint={t("settings.countriesHint")}>
            <Input id="p-langs" className={INPUT} value={form.languages} onChange={set("languages")} placeholder={t("settings.languagesPh")} />
          </Field>
        </div>
        <div className="border-t border-hairline pt-6">
          <h2 className="text-[18px] font-medium leading-snug tracking-[-0.01em] text-ink">{t("settings.callsEmails")}</h2>
          <p className="mt-1 text-[14px] leading-relaxed text-body">{t("settings.callsEmailsHint")}</p>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field id="p-sender" label={t("settings.signAs")} hint={t("settings.signAsHint")}>
            <Input id="p-sender" className={INPUT} value={form.sender_name} onChange={set("sender_name")} placeholder="Li Wei, Shenzhen Brightway Lighting" />
          </Field>
          <Field id="p-tz" label={t("settings.timezone")} hint={zone(form.timezone) !== form.timezone ? zone(form.timezone) : ""}>
            <Input id="p-tz" className={INPUT} list="tz-list" required value={form.timezone} onChange={set("timezone")} placeholder="Asia/Shanghai" />
            <datalist id="tz-list">
              {ZONES.map((z) => (
                <option key={z} value={z} />
              ))}
            </datalist>
          </Field>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field id="p-start" label={t("settings.availFrom")}>
            <Input id="p-start" className={INPUT} type="time" required value={form.work_start} onChange={set("work_start")} />
          </Field>
          <Field id="p-end" label={t("settings.until")} hint={t("settings.untilHint")}>
            <Input id="p-end" className={INPUT} type="time" required value={form.work_end} onChange={set("work_end")} />
          </Field>
        </div>
        <div className="flex justify-end border-t border-hairline pt-6">
          <Button type="submit" disabled={saving} data-testid="profile-save" className="h-10 rounded-lg bg-seal px-5 text-[14px] font-medium text-white shadow-none hover:bg-seal-deep focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-2">
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" strokeWidth={1.75} />} {t("settings.save")}
          </Button>
        </div>
      </form>
      <div className="space-y-6 [&>*]:!mt-0">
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
      </div>
    </div>
  );
}
