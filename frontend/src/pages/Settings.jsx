import { useEffect, useState } from "react";
import { Loader2, Save } from "lucide-react";
import { toast } from "sonner";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Textarea } from "../components/ui/textarea";
import { api, errMsg } from "../lib/api";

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
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  useEffect(() => {
    api
      .get("/profile")
      .then(({ data }) => setForm(toForm(data)))
      .catch((e) => toast.error(errMsg(e)));
  }, []);

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const { data } = await api.put("/profile", form); // the server splits the lists
      setForm(toForm(data));
      toast.success("Company profile saved");
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setSaving(false);
    }
  };

  if (!form)
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      </div>
    );

  return (
    <div className="mx-auto max-w-3xl px-8 py-10" data-testid="page-settings">
      <h1 className="font-display text-3xl font-bold text-slate-900">
        Settings <span className="text-xl font-medium text-slate-400">设置</span>
      </h1>
      <p className="mt-2 text-slate-600">Your company profile. Discovery uses it to find and rank buyers who fit what you sell.</p>

      <form onSubmit={save} className="mt-8 space-y-5 rounded-2xl border border-slate-200 bg-white p-6" data-testid="profile-form">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field id="p-name" label="Company name">
            <Input id="p-name" required value={form.company_name} onChange={set("company_name")} placeholder="Shenzhen Brightway Lighting" />
          </Field>
          <Field id="p-zh" label="Chinese name · 中文名">
            <Input id="p-zh" value={form.company_name_zh} onChange={set("company_name_zh")} placeholder="深圳明途照明" />
          </Field>
          <Field id="p-city" label="City">
            <Input id="p-city" value={form.city} onChange={set("city")} placeholder="Shenzhen, China" />
          </Field>
        </div>
        <Field id="p-products" label="What you sell" hint="One product per line.">
          <Textarea id="p-products" rows={4} value={form.products} onChange={set("products")} />
        </Field>
        <Field id="p-strengths" label="Why buyers choose you" hint="One per line: certifications, warranty, minimum order, lead time.">
          <Textarea id="p-strengths" rows={4} value={form.strengths} onChange={set("strengths")} />
        </Field>
        <Field id="p-buyers" label="Ideal buyers">
          <Textarea id="p-buyers" rows={3} value={form.ideal_buyers} onChange={set("ideal_buyers")} placeholder="Lighting distributors who supply hotels and restaurants" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-countries" label="Target countries" hint="Separate with commas.">
            <Input id="p-countries" value={form.target_countries} onChange={set("target_countries")} placeholder="Japan, Spain, Brazil" />
          </Field>
          <Field id="p-langs" label="Languages your team speaks" hint="Separate with commas.">
            <Input id="p-langs" value={form.languages} onChange={set("languages")} placeholder="Chinese, English" />
          </Field>
        </div>
        <div className="border-t border-slate-100 pt-5">
          <h2 className="font-display text-lg font-semibold text-slate-900">Calls and emails · 通话与邮件</h2>
          <p className="text-sm text-slate-500">Bridge only suggests call times inside your hours, and signs emails with your name.</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-sender" label="Sign emails as" hint="Your name and company, e.g. Li Wei, Shenzhen Brightway Lighting.">
            <Input id="p-sender" value={form.sender_name} onChange={set("sender_name")} placeholder="Li Wei, Shenzhen Brightway Lighting" />
          </Field>
          <Field id="p-tz" label="Your time zone">
            <Input id="p-tz" list="tz-list" required value={form.timezone} onChange={set("timezone")} placeholder="Asia/Shanghai" />
            <datalist id="tz-list">
              {ZONES.map((z) => (
                <option key={z} value={z} />
              ))}
            </datalist>
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="p-start" label="Available for calls from">
            <Input id="p-start" type="time" required value={form.work_start} onChange={set("work_start")} />
          </Field>
          <Field id="p-end" label="Until" hint="Export teams often take evening calls with Europe and the Americas.">
            <Input id="p-end" type="time" required value={form.work_end} onChange={set("work_end")} />
          </Field>
        </div>
        <div className="flex justify-end">
          <Button type="submit" disabled={saving} data-testid="profile-save" className="bg-slate-900 text-white hover:bg-slate-800">
            {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />} Save profile
          </Button>
        </div>
      </form>
    </div>
  );
}
