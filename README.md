# Bridge (Bridge出海)

**Zhihu Hackathon S3 · 湾区共创季, Track 3: AI × Going Global**

Bridge is an AI agent that helps a Chinese business go global. You describe who you
want to reach (for example, "LED distributors in Spain"). Bridge then:

1. **Finds people you never knew about.** It researches overseas companies and
   decision-makers and explains why each is a good match. It also brings in what
   Chinese founders on Zhihu say about that market.
2. **Emails them first,** in their language. You approve every email before it sends.
3. **Books a call across time zones** once they agree, and sends a calendar invite.
4. **Calls them in their language.** At the start of every call, the agent says it
   is an AI assistant.
5. **Learns from every call.** After each conversation it writes lessons into a
   playbook: rules to fix next time, and wins to keep doing. Each lesson is filed
   under the person, the company, the country, or everyone. The next call uses them.
   You can explore the playbook as an Obsidian-style web of countries, contacts,
   moods and lessons.

The playbook is the core idea. A typical AI salesperson starts every call from zero;
Bridge gets better with every conversation, country by country.

## Status

Under construction during the hackathon (Dec 5–7, 2026). See [PLAN.md](PLAN.md) for the
phases and [DEVLOG.md](DEVLOG.md) for the timestamped build log.

## Prior work (disclosure)

This repository starts from **Booked**, our project from **Vibecon SF 2026**:

- Repository: https://github.com/abhijandyala/Vibecon2026-win
- What Booked was: an AI phone receptionist and salesperson for small US home-service
  businesses, built on the Emergent platform. Only its sign-up and onboarding flow
  (Phase 1) was finished.
- What we reuse: the general project skeleton (FastAPI backend, React + Tailwind +
  shadcn/ui frontend), session handling, input-validation helpers and UI components.
- What we do **not** reuse: every Emergent service (login, storage, email, AI key,
  Stripe proxy), the Jev classifier, and Booked's home-service onboarding. These are
  removed in Phase 0.

The first commit (`Baseline: imported from Vibecon project Booked`) is that untouched
copy, so every change after it is visible in the git history. All of Bridge's core
features (the learning playbook and graph, contact discovery, multilingual outreach,
time-zone scheduling and international AI calls) are built new during this hackathon.
Booked's original product documents are kept in `docs/prior-work/booked/`.
