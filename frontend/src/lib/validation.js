const nanpOk = (ten) => ten.length === 10 && /[2-9]/.test(ten[0]) && /[2-9]/.test(ten[3]);

export const isValidPhone = (raw) => {
  const s = (raw || "").trim();
  if (!s || !/^[\d\s()+.-]+$/.test(s) || (s.includes("+") && (!s.startsWith("+") || s.split("+").length > 2))) return false;
  let digits = s.replace(/\D/g, "");
  if (s.startsWith("+")) {
    if (digits.startsWith("1")) return digits.length === 11 && nanpOk(digits.slice(1));
    return digits.length >= 8 && digits.length <= 15 && !digits.startsWith("0");
  }
  if (digits.length === 11 && digits.startsWith("1")) digits = digits.slice(1);
  return nanpOk(digits);
};

const LABEL = /^(?!-)[a-z0-9-]{1,63}(?<!-)$/;

export const isValidWebsite = (raw) => {
  let s = (raw || "").trim();
  if (!s || /\s/.test(s)) return false;
  if (/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(s)) {
    if (!/^https?:\/\//i.test(s)) return false;
    s = s.replace(/^https?:\/\//i, "");
  }
  let url;
  try {
    url = new URL(`https://${s}`);
  } catch {
    return false;
  }
  if (url.username || url.password || url.port) return false;
  const labels = url.hostname.split(".");
  return labels.length >= 2 && labels.every((l) => LABEL.test(l)) && /^[a-z]{2,63}$/.test(labels[labels.length - 1]);
};

export const PHONE_ERROR = "Enter a valid phone number";
export const WEBSITE_ERROR = "Enter a valid website, like mikesplumbing.com";
