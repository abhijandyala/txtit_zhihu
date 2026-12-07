"""v2 shot list (narration seconds of docs/video/txtit-demo-rough.mp4). Writes shots2.json.
kinds: head | broll | kinetic | tz | marquee | card
broll: clip, start (clip s at shot start), speed, crop [x,y,w,h] in the 1920x1080 clip (punch-in), title/sub.
Consecutive broll shots form one "window" section: the window tilts in once and pushes in slowly across it."""
import json
from pathlib import Path

LEARN_A = [40, 380, 1220, 686]        # the learning film, both cards
LEARN_CALL = [60, 540, 960, 540]      # call card: agent + buyer lines / "Lesson applied"
LEARN_NODE = [560, 540, 960, 540]     # playbook node "Strength" + Applied stats
HERO_FILM = [340, 495, 1040, 585]     # landing hero's Find film: query + best match
DISC_FIT = [500, 230, 960, 540]       # "Why they fit"
DISC_CONTACT = [960, 100, 960, 540]   # 91 fit + public contact details
ZHI_ALL = [500, 90, 1410, 793]        # Zhida summary + Zhihu-sourced tips
ZHI_LINKS = [520, 200, 1000, 563]     # the tips with their Zhihu links
PB_NOTE = [960, 300, 960, 540]        # lesson note: Why / From Zhihu / history
PB_EXPORT = [960, 0, 960, 540]        # Export to Obsidian + note title
EM_REPLY = [1000, 500, 920, 518]      # Spanish draft + 中文 + Approve & send
EM_TAG = [960, 300, 960, 540]         # their reply, "Proposed a time", translation
EM_LIST = [240, 160, 960, 540]        # contacts with status tags
MT_INVITE = [1000, 200, 920, 518]     # invite email + both-time-zones card
MT_APPROVE = [1000, 560, 920, 518]    # follow-up draft + Approve & send
CL_SUMMARY = [960, 140, 960, 540]     # call summary + next step
CL_CONFIRM = [960, 380, 960, 540]     # "To confirm"
RH_MODAL = [300, 120, 1320, 742]      # practice-call window
RH_LINES = [480, 360, 960, 540]       # transcript bubbles with translation

T_TX = ("Txtit", "Finds buyers · writes in their language · calls them")
T_ZH = ("Learns from Zhihu", "Zhihu search + Zhida")
T_LE = ("Learns from every call", "Lesson saved → used → stronger")
T_PB = ("Your playbook", "Every country, company, person and lesson")
T_FI = ("Find buyers", "One sentence in, real companies out")
T_SL = ("While you sleep", "Calls in the buyer's working hours")
T_TD = ("Today", "Your morning briefing, in Chinese")
T_EM = ("Emails in their language", "Nothing is sent without your approval")
T_MT = ("Booked in both time zones", "")
T_RH = ("Practice call", "With an AI buyer from that country")
T_LV = ("Live transcript", "Every line, translated")
T_AF = ("After the call", "Summary · to confirm · follow-up draft")


def b(a, z, clip, start, title, crop=None, speed=1.0, face=True):
    return {"a": a, "b": z, "kind": "broll", "clip": clip, "start": start, "speed": speed, "crop": crop,
            "title": title[0], "sub": title[1], "face": face}


def k(a, z, lines, key=()):
    return {"a": a, "b": z, "kind": "kinetic", "lines": lines, "key": list(key)}


SHOTS = [
    {"a": 0.00, "b": 6.90, "kind": "head"},
    {"a": 6.90, "b": 8.40, "kind": "card", "logo": True, "arc": True, "nocap": True,
     "lines": [["Txtit", "white"], ["Your AI salesperson for the world", "white"]]},
    b(8.40, 15.32, "hero.mp4", 0.3, T_TX),
    b(15.32, 16.95, "discover.mp4", 4.6, T_TX),                        # finds buyers
    b(16.95, 18.60, "email.mp4", 2.4, T_TX),                           # writes in their language
    b(18.60, 20.75, "rehearsal.mp4", 20.0, T_TX, RH_MODAL),            # calls them
    {"a": 20.75, "b": 23.70, "kind": "head", "zoom": 1.15},
    k(23.70, 25.00, [["learns", 200], ["over time.", 84]], key=["learns"]),
    {"a": 25.00, "b": 26.80, "kind": "head", "zoom": 1.15},
    k(26.80, 29.10, [["The first one is", 84], ["Zhihu.", 200]], key=["zhihu."]),
    b(29.10, 36.15, "zhihu.mp4", 0.0, T_ZH, ZHI_ALL),
    b(36.15, 41.90, "zhihu.mp4", 7.0, T_ZH, ZHI_LINKS),
    b(41.90, 44.20, "zhihu.mp4", 1.0, T_ZH, ZHI_ALL),
    {"a": 44.20, "b": 47.10, "kind": "head"},
    k(47.10, 49.00, [["The second is", 84], ["your own calls.", 140]], key=["calls."]),
    {"a": 49.00, "b": 50.45, "kind": "head", "zoom": 1.12},
    b(50.45, 55.40, "learning.mp4", 2.3, T_LE, LEARN_A, speed=0.5),
    b(55.40, 60.00, "learning.mp4", 4.78, T_LE, LEARN_CALL, speed=0.04),
    b(60.00, 63.40, "learning.mp4", 5.35, T_LE, LEARN_A),
    b(63.40, 67.20, "learning.mp4", 8.75, T_LE, LEARN_A),
    b(67.20, 69.20, "learning.mp4", 12.55, T_LE, LEARN_CALL),
    b(69.20, 73.30, "learning.mp4", 14.55, T_LE, LEARN_NODE),
    k(73.30, 77.90, [["When a call proves", 96], ["a Zhihu tip right,", 96], ["Txtit marks that tip as confirmed.", 64]],
      key=["zhihu", "confirmed."]),
    b(77.90, 84.90, "playbook.mp4", 0.0, T_PB),
    b(84.90, 87.10, "playbook.mp4", 10.0, T_PB, PB_NOTE),
    b(87.10, 89.45, "playbook.mp4", 12.2, T_PB, PB_EXPORT),
    k(89.45, 92.55, [["That's why every call", 104], ["makes the next one better.", 104]], key=["better."]),
    b(92.55, 95.50, "hero.mp4", 7.0, T_FI, HERO_FILM),
    b(95.50, 99.90, "hero.mp4", 0.0, T_FI, HERO_FILM),
    b(99.90, 101.70, "discover.mp4", 4.4, T_FI),
    b(101.70, 103.10, "discover.mp4", 6.2, T_FI, DISC_FIT),
    b(103.10, 105.70, "discover.mp4", 7.6, T_FI, DISC_CONTACT),
    {"a": 105.70, "b": 107.80, "kind": "head", "zoom": 1.12},
    {"a": 107.80, "b": 111.10, "kind": "tz"},
    b(111.10, 113.60, "rehearsal.mp4", 30.0, T_SL, RH_MODAL),
    b(113.60, 115.75, "calls.mp4", 8.0, T_SL, CL_SUMMARY),
    {"a": 115.75, "b": 118.00, "kind": "head"},
    k(118.00, 124.25, [["Point Txtit at buyers in", 72], ["China, Madrid, India,", 112], ["or anywhere,", 112],
                       ["and Txtit works in those languages too.", 52]],
      key=["china,", "madrid,", "india,", "anywhere,"]),
    b(124.25, 134.80, "today_zh.mp4", 0.0, T_TD, speed=0.6),
    b(134.80, 137.60, "email.mp4", 2.2, T_EM),
    b(137.60, 142.50, "email.mp4", 7.6, T_EM, EM_REPLY),
    b(142.50, 147.50, "email.mp4", 13.2, T_EM, EM_TAG),
    b(147.50, 151.70, "email.mp4", 15.0, T_EM, EM_LIST),
    b(151.70, 157.45, "meeting.mp4", 4.0, T_MT, MT_INVITE),
    b(157.45, 161.00, "rehearsal.mp4", 1.0, T_RH),
    b(161.00, 165.35, "rehearsal.mp4", 4.55, T_RH, RH_MODAL),
    {"a": 165.35, "b": 211.55, "kind": "head", "label": "REAL CALL  ·  TXTIT → MY PHONE", "label_a": 170.0, "label_b": 206.0},
    {"a": 211.55, "b": 216.10, "kind": "marquee"},
    b(216.10, 219.75, "rehearsal.mp4", 29.5, T_LV, RH_LINES),
    b(219.75, 221.00, "calls.mp4", 0.8, T_AF),
    b(221.00, 222.30, "calls.mp4", 2.2, T_AF, CL_SUMMARY),
    b(222.30, 223.50, "calls.mp4", 2.4, T_AF, CL_CONFIRM),
    b(223.50, 227.80, "meeting.mp4", 5.0, T_AF, MT_APPROVE),
    k(227.80, 233.90, [["Txtit never cold calls,", 104], ["never makes up a price,", 104],
                       ["never contacts anyone again after they say stop.", 52]], key=["stop."]),
    {"a": 233.90, "b": 238.85, "kind": "head", "zoom": 1.15},
    {"a": 238.85, "b": 242.30, "kind": "card", "logo": True, "arc": True, "nocap": True,
     "lines": [["Txtit", "white"], ["txtit.up.railway.app  ·  no sign-up", "seal"]]},
]

# sanity: contiguous, no gaps
for x, y in zip(SHOTS, SHOTS[1:]):
    assert abs(x["b"] - y["a"]) < 1e-6, (x, y)
Path(__file__).with_name("shots2.json").write_text(json.dumps(SHOTS, indent=1, ensure_ascii=False))
print(len(SHOTS), "shots")
