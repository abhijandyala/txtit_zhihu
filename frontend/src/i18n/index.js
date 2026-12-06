// English / 中文 for the whole app.
//
//   const { t, lang, setLang, pick, fmt } = useT();
//   t("contacts.title")                      -> "Contacts" / "联系人"
//   t("today.sent", { n: 3 })                -> "{n} emails sent" with n filled in
//   pick(call.summary, call.summary_zh)      -> the Chinese version when 中文 is on and it exists
//   fmt.dayTime(date)                        -> "Tue 8 Dec, 10:00" / "12月8日（周二）10:00"
//   country("Japan") language("Japanese") zone("Asia/Tokyo") mood("warm") -> 日本 / 日语 / 东京 / 热情 in 中文
//
// Dictionaries live in ./locales/<area>.js as { en: {...}, zh: {...} } with keys prefixed by the area
// ("calls.end"). A key missing in Chinese falls back to English; missing keys are logged once in development.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import DICTS from "./locales";

const STORE = "bridge.lang";
const LangContext = createContext(null);
const warned = new Set();

const DICT = { en: {}, zh: {} };
for (const d of DICTS) {
  Object.assign(DICT.en, d.en);
  Object.assign(DICT.zh, d.zh);
}

function fill(s, vars) {
  return vars ? s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] !== undefined && vars[k] !== null ? String(vars[k]) : m)) : s;
}

export function translate(lang, key, vars) {
  let s = DICT[lang]?.[key];
  if (s === undefined) {
    if (process.env.NODE_ENV !== "production" && !warned.has(`${lang}:${key}`)) {
      warned.add(`${lang}:${key}`);
      console.warn(`[i18n] missing ${lang} key: ${key}`);
    }
    s = DICT.en[key] ?? key;
  }
  return fill(s, vars);
}

const ZH_WEEK = "日一二三四五六";
const asDate = (d) => (d instanceof Date ? d : new Date(d));

export function makeFmt(lang) {
  const loc = lang === "zh" ? "zh-CN" : "en-GB";
  return {
    // 12月8日（周二） / Tue 8 Dec
    day: (d) => {
      d = asDate(d);
      return lang === "zh" ? `${d.getMonth() + 1}月${d.getDate()}日（周${ZH_WEEK[d.getDay()]}）` : d.toLocaleDateString(loc, { weekday: "short", day: "numeric", month: "short" });
    },
    // 10:00
    time: (d) => asDate(d).toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit", hour12: false }),
    // 12月8日（周二）10:00 / Tue 8 Dec, 10:00
    dayTime: (d) => {
      const f = makeFmt(lang);
      return lang === "zh" ? `${f.day(d)}${f.time(d)}` : `${f.day(d)}, ${f.time(d)}`;
    },
    // 2026年12月8日星期二 / Tuesday 8 December
    long: (d) => asDate(d).toLocaleDateString(loc, { weekday: "long", month: "long", day: "numeric" }),
  };
}

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    const saved = localStorage.getItem(STORE);
    if (saved === "en" || saved === "zh") return saved;
    return (navigator.language || "").toLowerCase().startsWith("zh") ? "zh" : "en";
  });

  useEffect(() => {
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  }, [lang]);

  // the browser remembers the choice; the profile remembers it across browsers
  const setLang = useCallback((l, { save = true } = {}) => {
    setLangState(l);
    localStorage.setItem(STORE, l);
    if (save) api.put("/profile/language", { ui_language: l }).catch(() => {});
  }, []);

  const value = useMemo(
    () => ({
      lang,
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      pick: (en, zh) => (lang === "zh" && zh ? zh : en || zh || ""),
      // names: shown in the app language when we know them, otherwise as given (no warning: names vary)
      country: (name) => (name && DICT[lang][`country.${name}`]) || name || "",
      language: (name) => (name && DICT[lang][`language.${name}`]) || name || "",
      zone: (tz) => (tz && DICT[lang][`tz.${tz}`]) || (tz ? tz.split("/").pop().replace(/_/g, " ") : ""),
      mood: (m) => (m && DICT[lang][`playbook.mood.${m}`]) || m || "",
      // a contact's name: "<company> team" (a team inbox Bridge named) reads "<company> 团队" in 中文
      person: (name) => (lang === "zh" && name ? name.replace(/ team$/i, " 团队") : name || ""),
      fmt: makeFmt(lang),
    }),
    [lang, setLang],
  );
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export const useT = () => useContext(LangContext);

// After sign-in: use the language saved in the profile if this browser has no choice yet.
export function useProfileLanguage(user) {
  const { setLang } = useT();
  useEffect(() => {
    if (!user || localStorage.getItem(STORE)) return;
    api
      .get("/profile")
      .then(({ data }) => (data.ui_language === "en" || data.ui_language === "zh") && setLang(data.ui_language, { save: false }))
      .catch(() => {});
  }, [user, setLang]);
}
