import axios from "axios";

// Empty in production: the backend is served from the same domain under /api.
const BASE = process.env.REACT_APP_BACKEND_URL || "";

export const API = `${BASE}/api`;
export const api = axios.create({ baseURL: API, withCredentials: true });

export const errMsg = (e, fallback = "Something went wrong. Try again.") => {
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d[0]?.msg) return d[0].msg.replace(/^Value error, /, "");
  if (d && typeof d === "object" && d.message) return d.message;
  if (!e?.response) return "Can't reach the server. Is the backend running?";
  return fallback;
};
