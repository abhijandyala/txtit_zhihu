from conftest import make_owner

def _sample(c):
    r = c.get("/contacts/sample.csv"); assert r.status_code == 200
    return r.content

def test_autosort_junk_keep_explicit(owner):
    r = owner.post("/contacts/import", files={"file": ("s.csv", _sample(owner), "text/csv")})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["imported"] == 8 and b["flagged"] == 2 and b["auto_sorting"] == "ok", b
    names = {f["name"] for f in b["flagged_rows"]}
    assert names == {"test test", "asdf"}, names
    contacts = owner.get("/contacts").json()
    clist = contacts if isinstance(contacts, list) else contacts.get("contacts", contacts.get("items", []))
    cn = {c["name"]: c for c in clist}
    assert "asdf" not in cn and "test test" not in cn
    assert cn["Dan Whitfield"]["type"] == "open_quote" and cn["Dan Whitfield"]["auto_sorted"]
    assert cn["Priya Raman"]["type"] == "past_customer" and cn["Priya Raman"]["auto_sorted"]
    assert cn["Tom Becker"]["type"] == "open_quote" and not cn["Tom Becker"]["auto_sorted"]
    fid = b["flagged_rows"][0]["flag_id"]
    other, _, _ = make_owner("jevother")
    assert other.post(f"/contacts/flagged/{fid}/keep").status_code == 404
    k = owner.post(f"/contacts/flagged/{fid}/keep"); assert k.status_code == 200, k.text
    c2 = owner.get("/contacts").json()
    c2 = c2 if isinstance(c2, list) else c2.get("contacts", c2.get("items", []))
    assert len(c2) == len(clist) + 1

def test_jev_failure_fallback(owner):
    r = owner.post("/contacts/import", files={"file": ("s.csv", _sample(owner), "text/csv")},
                   headers={"X-Simulate-Jev-Failure": "1"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["auto_sorting"] != "ok" and b["imported"] >= 8, b
    assert "unavailable" in r.text.lower() or b["auto_sorting"] in ("unavailable", "failed"), b
