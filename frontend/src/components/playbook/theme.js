// Colors, sizes and labels for the playbook web.

export const KIND = {
  you: { label: "Your company", zh: "你的公司", color: "#0F172A" },
  country: { label: "Country", zh: "国家", color: "#7F77DD" },
  company: { label: "Company", zh: "公司", color: "#888780" },
  contact: { label: "Contact", zh: "联系人", color: "#1D9E75" },
  rule: { label: "Rule", zh: "规则", color: "#D85A30" },
  win: { label: "Win", zh: "成功经验", color: "#639922" },
  interaction: { label: "Conversation", zh: "对话", color: "#CBD5E1" },
};

// A node's visual kind: lessons split into rules and wins.
export const visualKind = (n) => (n.kind === "lesson" ? n.lesson_type || "rule" : n.kind);

export const MOOD_GROUP = {
  warm: "positive", friendly: "positive", excited: "positive",
  formal: "neutral", neutral: "neutral",
  rushed: "negative", hesitant: "negative", skeptical: "negative", annoyed: "negative",
};
export const MOOD_COLOR = { positive: "#F59E0B", neutral: "#94A3B8", negative: "#DC2626" };
export const MOODS = Object.keys(MOOD_GROUP);
export const moodColor = (mood) => (mood ? MOOD_COLOR[MOOD_GROUP[mood] || "neutral"] : null);

// Display text for kinds, scopes and moods lives in i18n (playbook.kind.*, playbook.scope.*, playbook.mood.*).
export const SCOPE_LABEL = { person: "This person", company: "This company", country: "This country", everyone: "Everyone" };

export const radius = (n) => {
  const base = { you: 14, country: 9, company: 5.5, contact: 5.5, lesson: 4, interaction: 2.6 }[n.kind] || 4;
  return n.kind === "lesson" ? base + 1.6 * Math.min(Math.max(n.strength - 1, 0), 5) : base;
};

export const showsLabel = (n) => ["you", "country", "company", "contact"].includes(n.kind);

// A node's title in the app language: conversations are named "Call / Email / Practice call with <who>" when saved.
const CONV = { "Practice call": "practice", Call: "call", Email: "email" };
export const nodeTitle = (n, t, pick, person = (x) => x) => {
  const m = n?.kind === "interaction" && /^(Practice call|Call|Email) with (.+)$/.exec(n.title || "");
  if (m) return t(`playbook.conv.${CONV[m[1]]}`, { who: person(m[2]) });
  return n?.kind === "contact" ? person(n.title) : pick(n?.title, n?.data?.zh);
};
