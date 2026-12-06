import axios from "axios";
import { translate } from "../i18n";

// Empty in production: the backend is served from the same domain under /api.
const BASE = process.env.REACT_APP_BACKEND_URL || "";

export const API = `${BASE}/api`;
export const api = axios.create({ baseURL: API, withCredentials: true });

const currentLang = () => {
  try {
    return localStorage.getItem("bridge.lang") || "en";
  } catch {
    return "en";
  }
};

export const errMsg = (e, fallback) => {
  const lang = currentLang();
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d[0]?.msg) return d[0].msg.replace(/^Value error, /, "");
  if (d && typeof d === "object" && d.message) return d.message;
  if (!e?.response) return translate(lang, "common.serverDown");
  return fallback ?? translate(lang, "common.somethingWrong");
};
