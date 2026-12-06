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

// The page's language on every request: the server adds Chinese for AI-written English only in 中文 mode.
api.interceptors.request.use((config) => {
  config.headers["X-UI-Lang"] = currentLang();
  return config;
});

const FIELD_LABEL = {
  company_name: "settings.companyName", company_name_zh: "settings.companyNameZh", city: "settings.city",
  ideal_buyers: "settings.idealBuyers", sender_name: "settings.signAs", timezone: "settings.timezone",
  work_start: "settings.availFrom", work_end: "settings.until", owner_email: "settings.be.yourEmail",
};

// The server's English refusals, in Chinese for 中文 mode ($1… = the parts that vary). Unknown ones show as sent.
const SERVER_ZH = [
  [/^A search is already running/, "已有一次搜索在进行中，请等它完成。"],
  [/^Describe who you want to reach/, "请描述你想联系的客户，例如“西班牙面向小型酒店的LED分销商”。"],
  [/^Fill in your company profile in Settings first/, "请先在设置中填写公司资料（名称和产品）。"],
  [/^(Contact|Meeting|Message|Sent message|Lesson|Discovery) not found.*|^No such (contact|match)$|^Not found$/, "找不到该内容，可能已被删除。"],
  [/^Only unsent drafts can be edited/, "只能编辑未发送的草稿。"],
  [/^Test mode is on but OUTREACH_TEST_TO/, "测试模式已开启，但还没有设置测试收件箱（OUTREACH_TEST_TO），无法发送。"],
  [/^No address to send the briefing to/, "还没有简报的收件地址：请在设置中填写你的邮箱（测试模式下需设置 OUTREACH_TEST_TO）。"],
  [/^(That doesn't look like an email address|That email address doesn't look right|Enter a valid email address)$/, "邮箱地址格式不正确。"],
  [/^The briefing couldn't be written right now/, "暂时无法生成简报，请稍后再试。"],
  [/^This call was processed without an error/, "这通电话已处理完毕，无需重试。"],
  [/^This contact has no email address/, "该联系人没有邮箱地址，请先添加再发送。"],
  [/^This contact is on your do-not-contact list; Bridge won't book/, "该联系人在禁止联系名单中，Bridge 不会为其预约会议。"],
  [/^This contact is on your do-not-contact list/, "该联系人在禁止联系名单中，Bridge 不会再联系对方。"],
  [/^(.+) asked not to be contacted\.?$/, "$1 已要求不再联系。"],
  [/^This email is already being sent/, "这封邮件正在发送中。"],
  [/^This (invite|message) was already sent/, "已经发送过了。"],
  [/^Use 24-hour time like 09:00/, "请使用24小时制时间，例如 09:00。"],
  [/^Work hours must end after they start/, "结束时间必须晚于开始时间。"],
  [/^You've already (emailed this contact|sent a first email)/, "你已经给这位联系人发过首封邮件，请回复对方的来信。"],
  [/^Zhihu isn't answering right now/, "知乎暂时没有响应，请稍后再试。"],
  [/^Zhihu had nothing usable/, "知乎上暂时没有这个市场的有用内容。"],
  [/^Daily limit reached \((\d+) emails/, "已达到每日上限（24小时内 $1 封邮件），请明天再试。"],
  [/^Fill in the (\d+) placeholders? first: (.+)$/, "请先填写 $1 处待确认内容：$2"],
  [/^(Resend refused the email|Sending failed)/, "发送失败，请稍后重试。"],
  [/^Unknown time zone: (\S+)/, "未知时区：$1（请使用 Asia/Shanghai 这样的名称）"],
  [/^Company name is required/, "必填"],
  [/^String should have at most (\d+) characters?/, "最多 $1 个字符"],
  [/^Please sign in/, "请先登录。"],
  [/^Wrong email or password/, "邮箱或密码不正确。"],
  [/^An account with that email already exists/, "该邮箱已注册，请直接登录。"],
  [/^That email is reserved/, "该邮箱不可用。"],
  [/^Phone calls need a public https address/, "电话通话需要一个公网 https 地址（请先运行 scripts/tunnel.sh）。"],
  [/^Couldn't check replies/, "暂时无法检查回复，请稍后再试。"],
  [/^The AI service is busy or unreachable/, "AI 服务繁忙或无法连接，请稍后再试。"],
  [/^The AI couldn't give a usable answer/, "AI 这次没有给出可用的回答，请重试。"],
  [/^The database is restarting/, "数据库正在重启，请稍后再试。"],
  [/^Twilio couldn't be reached/, "电话服务（Twilio）暂时无法连接，请稍后再试。"],
  [/^Twilio refused the call \((\d+)\)/, "电话服务拒绝了这通电话（$1）。"],
  [/^Something went wrong on our side/, "服务器出了点问题，请重试。"],
  [/^The AI couldn't read this conversation/, "AI 暂时无法读取这段对话，请稍后再试。"],
];

const inLang = (lang, msg) => {
  if (lang !== "zh" || !msg) return msg;
  for (const [re, zh] of SERVER_ZH) {
    const m = re.exec(msg);
    if (m) return zh.replace(/\$(\d)/g, (_, i) => m[Number(i)] ?? "");
  }
  return msg;
};

export const errMsg = (e, fallback) => {
  const lang = currentLang();
  const d = e?.response?.data?.detail;
  // a demo limit: show our own text in the visitor's language (the server's detail is English)
  const limit = e?.response?.status === 429 && e.response.headers?.["x-limit-kind"];
  if (limit) {
    const text = translate(lang, `demo.limit.${limit}`);
    if (text && text !== `demo.limit.${limit}`) return text;
  }
  // a call rule (who may be phoned, when): the server sends a code + values, we show our own text
  const ruleHeader = e?.response?.headers?.["x-call-rule"];
  if (ruleHeader) {
    try {
      const { code, params = {} } = JSON.parse(ruleHeader);
      const local = Object.fromEntries(Object.keys(params).filter((k) => !k.endsWith("_zh"))
        .map((k) => [k, (lang === "zh" && params[`${k}_zh`]) || params[k]]));
      const text = translate(lang, `calls.rule.${code}`, local);
      if (text && text !== `calls.rule.${code}`) return text;
    } catch {
      /* fall back to the server's English text */
    }
  }
  if (typeof d === "string") return inLang(lang, d);
  if (Array.isArray(d) && d[0]?.msg) {
    // a form field the server refused: name the field, in the page's language
    const field = FIELD_LABEL[d[0].loc?.[d[0].loc.length - 1]];
    const msg = inLang(lang, d[0].msg.replace(/^Value error, /, ""));
    return field ? `${translate(lang, field)}${lang === "zh" ? "：" : ": "}${msg}` : msg;
  }
  if (d && typeof d === "object" && d.message) return d.message;
  if (!e?.response) return translate(lang, "common.serverDown");
  return fallback ?? translate(lang, "common.somethingWrong");
};
