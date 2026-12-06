"""Dev check for Card 4.4 without dialling anyone. Needs the backend on :8010 and scripts/tunnel.sh running.
Run from backend/:  .venv/bin/python -m scripts.check_phone

  1. Twilio's signature algorithm matches Twilio's own library on its documented example
  2. POST /api/calls refuses a phone call in test mode while CALL_TEST_TO is empty (and says what to do)
  3. start_phone_call with a fake dialler (CALL_TEST_TO set in this process only): the number dialled is the test
     phone, the TwiML streams to wss://<tunnel>/api/calls/twilio/stream with the call id and a one-time token
  4. acting as Twilio over the public tunnel: a wrong token is refused; the right one runs the call: a Japanese buyer
     (text-to-speech, mu-law 8 kHz, real time) talks with the agent, the agent hangs up itself, the transcript is saved;
     the token can't be used twice
  5. status callbacks through the tunnel: a correctly signed one is applied, a forged one gets 403, an unanswered
     call ends as no_answer, and a finished call never moves backwards
"""
import asyncio
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402
import websockets  # noqa: E402

from calls import phone, twilio  # noqa: E402
from calls.realtime import SSL  # noqa: E402
from core import close_db, db, init_db  # noqa: E402
from playbook import store  # noqa: E402
from scripts.check_bridge import JA, pcm24k_to_ulaw8k, tts  # noqa: E402
from settings import settings  # noqa: E402

LOCAL = "http://localhost:8010/api"
FAKE_PHONE = "+14155550123"
LINES = ["はい、大丈夫です。弊社は東京でホテル向けの照明を扱っております。どのような製品がございますか。",
         "わかりました。社内で検討しますので、資料をメールでお送りください。ありがとうございました。失礼いたします。"]


def check_signature_algorithm():
    from twilio.request_validator import RequestValidator  # dev-only dependency, for this comparison
    url = "https://mycompany.com/myapp.php?foo=1&bar=2"
    params = {"CallSid": "CA1234567890ABCDE", "Caller": "+12349013030", "Digits": "1234",
              "From": "+12349013030", "To": "+18005551212"}
    theirs = RequestValidator("12345").compute_signature(url, params)
    ours = twilio.signature(url, params.items(), "12345")
    print(f"[1] signature: ours {ours} / Twilio's library {theirs}")
    assert ours == theirs


async def fake_dial(captured):
    async def dial(to, twiml, status_url, limit):
        captured.update(to=to, twiml=twiml, status_url=status_url, limit=limit)
        return f"CAfake{int(time.time())}"
    return dial


async def twilio_stream(ws_url: str, call_id: str, token: str, audio: list[bytes]) -> dict:
    """Behaves like Twilio Media Streams for one answered call."""
    got = {"bytes": 0, "clears": 0, "closed_by_server": False, "close_code": None}
    async with websockets.connect(ws_url, ssl=SSL, open_timeout=20) as ws:
        sid = "MZsimulated"
        await ws.send(json.dumps({"event": "connected", "protocol": "Call", "version": "1.0.0"}))
        await ws.send(json.dumps({"event": "start", "streamSid": sid, "start": {
            "streamSid": sid, "callSid": "CAfake", "tracks": ["inbound"], "customParameters": {"call": call_id, "t": token},
            "mediaFormat": {"encoding": "audio/x-mulaw", "sampleRate": 8000, "channels": 1}}}))
        state = {"first": None, "last": 0.0, "turn_bytes": 0}

        async def receive():
            try:
                async for raw in ws:
                    m = json.loads(raw)
                    if m.get("event") == "media":
                        n = len(base64.b64decode(m["media"]["payload"]))
                        got["bytes"] += n
                        now = time.monotonic()
                        if state["first"] is None or now - state["last"] > 2.0:
                            state["first"], state["turn_bytes"] = now, 0
                        state["turn_bytes"] += n
                        state["last"] = now
                    elif m.get("event") == "clear":
                        got["clears"] += 1
            except websockets.ConnectionClosed as e:
                got["close_code"] = e.code
            got["closed_by_server"] = True

        def agent_done_talking() -> bool:  # what's been received has finished "playing" and nothing new came
            if state["first"] is None:
                return False
            play_end = state["first"] + state["turn_bytes"] / 8000
            return time.monotonic() > max(play_end + 0.5, state["last"] + 1.2)

        rx = asyncio.create_task(receive())
        queue = list(audio)
        buf, loop = b"", asyncio.get_running_loop()
        next_at, started = loop.time(), time.monotonic()
        while not got["closed_by_server"] and time.monotonic() - started < 150:
            if not buf and queue and agent_done_talking():
                buf = queue.pop(0)
                state["first"] = None
                print(f"    buyer speaks line {len(audio) - len(queue)}")
            chunk, buf = (buf[:160], buf[160:]) if buf else (b"\xff" * 160, b"")
            chunk = chunk.ljust(160, b"\xff")
            try:
                await ws.send(json.dumps({"event": "media", "streamSid": sid,
                                          "media": {"track": "inbound", "payload": base64.b64encode(chunk).decode()}}))
            except websockets.ConnectionClosed:
                break
            next_at += 0.02
            await asyncio.sleep(max(0, next_at - loop.time()))
        if not got["closed_by_server"]:
            await ws.send(json.dumps({"event": "stop", "streamSid": sid}))
        await asyncio.wait_for(rx, 10)
    return got


async def refused(ws_url: str, call_id: str, token: str) -> int | None:
    async with websockets.connect(ws_url, ssl=SSL, open_timeout=20) as ws:
        await ws.send(json.dumps({"event": "start", "streamSid": "MZx", "start": {
            "streamSid": "MZx", "callSid": "CAx", "customParameters": {"call": call_id, "t": token}}}))
        try:
            await asyncio.wait_for(ws.recv(), 10)
        except websockets.ConnectionClosed as e:
            return e.code
    return None


async def post_status(base: str, call_id: str, form: dict, forge: bool = False) -> int:
    url = f"{base}{phone.STATUS_PATH}?call={call_id}"
    sig = twilio.signature(url, form.items(), settings.twilio_auth_token)
    if forge:
        sig = "AAAA" + sig[4:]
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(url, data=form, headers={"X-Twilio-Signature": sig})
    return r.status_code


async def main() -> None:
    check_signature_algorithm()
    base = settings.public_base_url
    assert base.startswith("https://"), "start scripts/tunnel.sh first"
    await init_db()
    async with httpx.AsyncClient(base_url=LOCAL, timeout=60) as c:
        assert (await c.post("/auth/demo", params={"shared": 1})).status_code == 200
        people = await store.ensure_people("user_demo", country="Japan", company="Phonecheck Shoji", contact="Phonecheck team")
        contact = people["contact"]["id"]
        await store.update_node("user_demo", contact, data={"phone": "+81300000002", "is_team": True})
        try:
            print(f"\n[2] POST /api/calls in test mode with CALL_TEST_TO {'set' if settings.call_test_to else 'empty'}")
            chk = (await c.get("/calls/check", params={"contact_id": contact})).json()
            print(f"    /calls/check: allowed={chk['allowed']} public_url_set={chk['public_url_set']} | {chk['reason']}")
            assert chk["public_url_set"]
            if not settings.call_test_to:
                r = await c.post("/calls", json={"contact_id": contact, "channel": "phone"})
                print(f"    -> HTTP {r.status_code}: {r.json()['detail']}")
                assert r.status_code == 409 and "CALL_TEST_TO" in r.json()["detail"]

            print("\n[3] start_phone_call with a fake dialler")
            os.environ["CALL_TEST_TO"] = FAKE_PHONE
            captured = {}
            call = await phone.start_phone_call("user_demo", contact, dial=await fake_dial(captured))
            ws_url = re.search(r'Stream url="([^"]+)"', captured["twiml"]).group(1)
            token = re.search(r'name="t" value="([^"]+)"', captured["twiml"]).group(1)
            print(f"    dialled {captured['to']} (contact's real number {call['real_to_number']}), test_mode={call['test_mode']}")
            print(f"    stream {ws_url}, status callback {captured['status_url'].replace(base, '<tunnel>')}, limit {captured['limit']}s")
            assert captured["to"] == FAKE_PHONE and call["real_to_number"] == "+81300000002" and call["test_mode"]
            assert ws_url == base.replace("https://", "wss://") + phone.STREAM_PATH and f'value="{call["id"]}"' in captured["twiml"]

            print("\n[4] acting as Twilio through the tunnel")
            code = await refused(ws_url, call["id"], "wrong-token")
            print(f"    wrong token -> closed with {code}")
            assert code == 4403
            audio = [pcm24k_to_ulaw8k(await tts(t, "ja")) for t in LINES]
            got = await twilio_stream(ws_url, call["id"], token, audio)
            for _ in range(50):  # the bridge hangs up first, then saves the call
                row = (await c.get(f"/calls/{call['id']}")).json()
                if row["status"] != "in_progress":
                    break
                await asyncio.sleep(0.2)
            print(f"    agent audio received {got['bytes'] / 8000:.1f}s, clears {got['clears']}, closed by server {got['closed_by_server']}")
            for line in row["transcript"]:
                print(f"    {line['t']:6.1f}s {line['who']:5}: {line['text'][:110]}")
            print(f"    call row: status={row['status']} outcome={row['outcome']} duration={row['duration_s']}s language={row['language']}")
            assert got["bytes"] > 8000 * 5 and got["closed_by_server"], "the agent spoke and hung up"
            assert row["status"] == "completed" and row["language"] == "Japanese"
            agent = [l for l in row["transcript"] if l["who"] == "agent"]
            them = [l for l in row["transcript"] if l["who"] == "them"]
            assert agent and them and "AI" in agent[0]["text"] and all(JA.search(l["text"]) for l in agent)
            assert "stream_token" not in row
            again = await refused(ws_url, call["id"], token)
            print(f"    same token again -> closed with {again}")
            assert again == 4403

            print("\n[5] status callbacks through the tunnel")
            s1 = await post_status(base, call["id"], {"CallSid": "CAfake", "CallStatus": "completed", "CallDuration": "61"})
            s2 = await post_status(base, call["id"], {"CallSid": "CAfake", "CallStatus": "ringing"}, forge=True)
            s3 = await post_status(base, call["id"], {"CallSid": "CAfake", "CallStatus": "ringing"})
            row2 = (await c.get(f"/calls/{call['id']}")).json()
            print(f"    signed completed -> {s1}; forged -> {s2}; late 'ringing' -> {s3}, status stays {row2['status']}, "
                  f"duration {row2['duration_s']}s (bridge's own)")
            assert (s1, s2, s3) == (204, 403, 204) and row2["status"] == "completed" and row2["duration_s"] == row["duration_s"]
            unanswered = await phone.start_phone_call("user_demo", contact, dial=await fake_dial({}))
            for st in ("initiated", "ringing", "no-answer"):
                assert await post_status(base, unanswered["id"], {"CallSid": "CAfake2", "CallStatus": st}) == 204
            row3 = (await c.get(f"/calls/{unanswered['id']}")).json()
            print(f"    unanswered call: initiated -> ringing -> no-answer = {row3['status']}")
            assert row3["status"] == "no_answer"
            print("\nCARD 4.4 CHECK PASSED (no phone was dialled)")
        finally:
            await db().execute("DELETE FROM nodes WHERE owner_id = 'user_demo' AND id = ANY($1::text[])",
                               [contact, people["company"]["id"]])
            await close_db()


if __name__ == "__main__":
    asyncio.run(main())
