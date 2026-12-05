import httpx
from conftest import BASE
def test_no_session_rejected():
    assert httpx.get(f"{BASE}/onboarding").status_code == 401
def test_session_ok(owner):
    r = owner.get("/onboarding"); assert r.status_code == 200 and "business" in r.json()
