"""Sending (and receiving) email from our own domain through Resend (Card 6.5).
Run from backend/ (uses RESEND_API_KEY from backend/.env; the key is never printed):

  .venv/bin/python -m scripts.resend_domain add DOMAIN      register the domain, print the DNS records to add
  .venv/bin/python -m scripts.resend_domain status DOMAIN   ask Resend to check the records, show what's verified

Replies: if Resend lists a receiving (MX) record for the domain, replies can come to reply+…@DOMAIN; otherwise keep
using the receiving address Resend gives the account (…@<id>.resend.app) as RESEND_INBOUND_DOMAIN.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from settings import settings  # noqa: E402

API = "https://api.resend.com"


def client() -> httpx.Client:
    settings.require("RESEND_API_KEY")
    return httpx.Client(base_url=API, timeout=30, headers={"Authorization": f"Bearer {settings.resend_api_key}"})


def find(c: httpx.Client, name: str) -> dict | None:
    r = c.get("/domains")
    r.raise_for_status()
    return next((d for d in r.json().get("data", []) if d["name"] == name), None)


def show(d: dict) -> None:
    print(f"\n{d['name']}: status {d.get('status')} (region {d.get('region')})")
    records = d.get("records") or []
    if not records:
        return
    print("\nAdd these DNS records at your domain registrar (copy each value exactly):\n")
    print(f"  {'type':6} {'name / host':42} {'priority':8} {'status':10} value")
    for r in records:
        print(f"  {r.get('type', ''):6} {r.get('name', ''):42} {str(r.get('priority') or ''):8} {r.get('status', ''):10} {r.get('value', '')}")
    print("\n(name/host is relative to the domain at most registrars; TTL: Auto or 300.)")


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] not in ("add", "status"):
        print(__doc__)
        sys.exit(1)
    cmd, name = sys.argv[1], sys.argv[2].strip().lower()
    with client() as c:
        d = find(c, name)
        if cmd == "add" and not d:
            r = c.post("/domains", json={"name": name, "region": "ap-northeast-1"})  # Tokyo: closest to Singapore + China
            if r.status_code >= 300:
                print(f"Resend refused: {r.status_code} {r.text[:300]}")
                sys.exit(1)
            d = r.json()
        if not d:
            print(f"{name} is not in Resend yet: run 'add' first")
            sys.exit(1)
        if cmd == "status":
            c.post(f"/domains/{d['id']}/verify")
        full = c.get(f"/domains/{d['id']}").json()
        show(full)
        if full.get("status") == "verified":
            print(f"\nVerified: set EMAIL_FROM=bridge@{name} on the server.")


if __name__ == "__main__":
    main()
