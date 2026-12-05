// Empty pages for Phase 0. Phases 1–4 replace each one.
const PAGES = {
  playbook: {
    title: "Playbook",
    zh: "经验库",
    body: "Every call and email adds lessons here, filed by person, company, country or everyone, and shown as a web you can explore.",
    phase: "Phase 1",
  },
  discover: {
    title: "Discover",
    zh: "发现",
    body: "Describe who you want to reach, like \"LED distributors in Spain\", and get ranked matches with the reason each one fits.",
    phase: "Phase 2",
  },
  contacts: {
    title: "Contacts",
    zh: "联系人",
    body: "People you're talking to: first emails waiting for your approval, replies, and calls booked across time zones.",
    phase: "Phase 3",
  },
  calls: {
    title: "Calls",
    zh: "通话",
    body: "AI calls in the contact's language, with transcripts and the lessons each call taught the playbook.",
    phase: "Phase 4",
  },
  settings: {
    title: "Settings",
    zh: "设置",
    body: "Your company, your working hours and time zone, and which languages your agent speaks.",
    phase: "Phase 5",
  },
};

export default function Placeholder({ page }) {
  const p = PAGES[page];
  return (
    <div className="mx-auto max-w-3xl px-8 py-10" data-testid={`page-${page}`}>
      <h1 className="font-display text-3xl font-bold text-slate-900">
        {p.title} <span className="text-xl font-medium text-slate-400">{p.zh}</span>
      </h1>
      <p className="mt-3 max-w-xl text-slate-600">{p.body}</p>
      <div className="mt-8 rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
        Coming in {p.phase}
      </div>
    </div>
  );
}
