// The live feed of a call (WS /api/calls/{id}/events): everything so far, then each new event until "processed".
import { API } from "./api";

export function watchCall(callId, onEvent) {
  const base = API.startsWith("http") ? API.replace(/\/api$/, "") : window.location.origin;
  const ws = new WebSocket(`${base.replace(/^http/, "ws")}/api/calls/${callId}/events`);
  ws.onmessage = (e) => {
    try {
      onEvent(JSON.parse(e.data));
    } catch {}
  };
  return () => {
    try {
      ws.close();
    } catch {}
  };
}

export const OUTCOME_LABEL = {
  meeting_booked: "Meeting booked",
  samples_requested: "Samples requested",
  quote_requested: "Quote requested",
  info_by_email: "Info by email",
  follow_up_with_team: "Follow-up with their team",
  call_back_later: "Call back later",
  not_interested: "Not interested",
  wrong_person: "Wrong person",
  no_answer: "No answer",
  other: "Other",
};

export const CHANNEL_LABEL = { phone: "Phone", browser: "Browser (practice)", rehearsal: "Rehearsal (AI buyer)" };

export function clock(s) {
  s = Math.max(0, Math.floor(s || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
