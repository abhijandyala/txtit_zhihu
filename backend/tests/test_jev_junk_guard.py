import os
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8001").rstrip("/") + "/api"
H = {"Authorization": "Bearer test_session_owner_b_phase1"}


def _import(csv_text: str) -> dict:
    r = requests.post(f"{BASE}/contacts/import", headers=H, files={"file": ("c.csv", csv_text, "text/csv")}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def test_single_real_looking_row_is_imported():
    for row in ("tscheck A,4085550100", "tscheck iso,4085550111"):
        d = _import(f"name,phone\n{row}\n")
        assert d["imported"] == 1 and d["flagged"] == 0, d


def test_obvious_junk_still_flagged():
    d = _import("name,phone,email\ntest test,555-555-5555,\nasdf,,asdf@asdf.com\nBea Lin,(408) 555-0112,\n")
    assert d["imported"] == 1 and d["flagged"] == 2, d


def test_sample_csv_8_imported_2_flagged():
    sample = requests.get(f"{BASE}/contacts/sample.csv", timeout=10).text
    d = _import(sample)
    assert d["imported"] == 8 and d["flagged"] == 2, d


def test_auto_sort_types_with_anchor_context():
    d = _import('name,phone,notes\nAl Gore,(408) 555-0111,"quoted $2,400 repipe, waiting on approval"\nBea Lin,(408) 555-0112,fixed sink 2024\n')
    types = {p["name"]: (p["type"], p["auto_sorted"]) for p in d["preview"]}
    assert types == {"Al Gore": ("open_quote", True), "Bea Lin": ("past_customer", True)}, types
