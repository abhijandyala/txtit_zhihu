// Colors, sizes and labels for the playbook web: an Obsidian-style vault in Txtit's monochrome system.
// Ink for your company, greys for the world around it, ink rings for lessons. Vermilion (ACCENT) is kept for the
// learning-moment glow and the selected note only.

export const INK = "#27292D";
export const ACCENT = "#D4401D";
export const LINK = "#D3D7DC";
export const LABEL = "#636D7A";

// Shared Booked-style class strings for the playbook's toolbar, note pane and dialogs.
// primary = vermilion, the one action to take in a view; label = sentence-case field label / small heading;
// tag = mono uppercase, for data labels only (kind · scope · strength).
export const UI = {
  primary: "h-8 gap-2 rounded-lg bg-seal px-3 text-[13px] sm:h-9 sm:px-4 sm:text-[14px] font-medium text-white shadow-none hover:bg-seal-deep focus-visible:ring-2 focus-visible:ring-seal focus-visible:ring-offset-1",
  secondary: "h-8 gap-2 rounded-lg border-hairline bg-white px-3 text-[13px] sm:h-9 sm:px-3.5 sm:text-[14px] font-medium text-ink shadow-none hover:bg-fill hover:text-ink",
  input: "h-10 rounded-lg border-hairline bg-white text-[14px] shadow-none placeholder:text-body/50 focus-visible:border-ink focus-visible:ring-0 disabled:bg-paper md:text-[14px]",
  label: "text-[13px] font-medium text-ink",
  heading: "text-base font-medium tracking-[-0.01em] text-ink",
  tag: "lp-mono text-[11px] font-normal uppercase tracking-[0.08em] text-[rgb(99,109,122)]",
  dialog: "max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] gap-5 overflow-y-auto rounded-panel border-hairline bg-white p-6 shadow-[0_24px_60px_-20px_rgba(39,41,45,0.25)] sm:rounded-panel sm:p-8",
  dialogHeader: "space-y-2 pr-6 text-left",
  dialogTitle: "text-[24px] font-medium leading-tight tracking-[-0.02em] text-ink",
  dialogDesc: "text-[15px] leading-relaxed text-body",
  icon: { className: "h-4 w-4", strokeWidth: 1.75 },
};

// `color` is the fill (or the ring colour for lessons); `shape` says how a swatch / node is drawn:
// dot = filled circle, ring = hollow ink ring (a rule), target = ink ring with a centre mark (a win).
export const KIND = {
  you: { label: "Your company", zh: "你的公司", color: INK, shape: "dot" },
  country: { label: "Country", zh: "国家", color: "#3A3D42", shape: "dot" },
  company: { label: "Company", zh: "公司", color: "#7F858E", shape: "dot" },
  contact: { label: "Contact", zh: "联系人", color: "#A3A9B1", shape: "dot" },
  rule: { label: "Rule", zh: "规则", color: INK, shape: "ring" },
  win: { label: "Win", zh: "成功经验", color: INK, shape: "target" },
  interaction: { label: "Conversation", zh: "对话", color: "#CDD1D6", shape: "dot" },
};

// Inline style for a small legend swatch of a kind (use on a span with a fixed size and rounded-full).
export const swatchStyle = (k, on = true) => {
  const { color, shape } = KIND[k] || KIND.company;
  const base = { opacity: on ? 1 : 0.35, boxSizing: "border-box" };
  if (shape === "ring") return { ...base, border: `1.5px solid ${color}`, background: "#fff" };
  if (shape === "target") return { ...base, border: `1.5px solid ${color}`, background: `radial-gradient(circle, ${color} 0 28%, #fff 34%)` };
  return { ...base, background: color };
};

// A node's visual kind: lessons split into rules and wins.
export const visualKind = (n) => (n.kind === "lesson" ? n.lesson_type || "rule" : n.kind);

export const MOOD_GROUP = {
  warm: "positive", friendly: "positive", excited: "positive",
  formal: "neutral", neutral: "neutral",
  rushed: "negative", hesitant: "negative", skeptical: "negative", annoyed: "negative",
};
// Muted on purpose: the mood ring is a quiet hint, not a second accent.
export const MOOD_COLOR = { positive: "#5E9E7A", neutral: "#B4B9C0", negative: "#C0504A" };
export const MOODS = Object.keys(MOOD_GROUP);
export const moodColor = (mood) => (mood ? MOOD_COLOR[MOOD_GROUP[mood] || "neutral"] : null);

// Display text for kinds, scopes and moods lives in i18n (playbook.kind.*, playbook.scope.*, playbook.mood.*).
export const SCOPE_LABEL = { person: "This person", company: "This company", country: "This country", everyone: "Everyone" };

// Small, Obsidian-like nodes: a base size per kind, lessons grow with strength, and every node grows a little with
// how connected it is (`degree`, optional).
export const radius = (n, degree = 0) => {
  const base = { you: 9, country: 5, company: 3.4, contact: 3.4, lesson: 3, interaction: 2.2 }[n.kind] || 3;
  const strength = n.kind === "lesson" ? 0.9 * Math.min(Math.max((n.strength || 1) - 1, 0), 5) : 0;
  const links = n.kind === "you" ? 0 : Math.min(Math.sqrt(degree) * 0.45, 2.5);
  return base + strength + links;
};

export const showsLabel = (n) => ["you", "country", "company", "contact"].includes(n.kind);

// A node's title in the app language: conversations are named "Call / Email / Practice call with <who>" when saved.
const CONV = { "Practice call": "practice", Call: "call", Email: "email" };
export const nodeTitle = (n, t, pick, person = (x) => x) => {
  const m = n?.kind === "interaction" && /^(Practice call|Call|Email) with (.+)$/.exec(n.title || "");
  if (m) return t(`playbook.conv.${CONV[m[1]]}`, { who: person(m[2]) });
  return n?.kind === "contact" ? person(n.title) : pick(n?.title, n?.data?.zh);
};
