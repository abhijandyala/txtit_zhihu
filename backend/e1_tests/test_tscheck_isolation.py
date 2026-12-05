from conftest import make_owner
PDF=b"%PDF-1.4\n%%EOF"
def test_isolation(owner):
    owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck isoA","cell_phone":"(408) 555-0142","website":"a.com","final":True})
    fid=owner.post("/files",files={"file":("tscheck-iso.pdf",PDF,"application/pdf")}).json()
    fid=fid.get("file_id") or fid.get("id") or fid.get("file",{}).get("file_id")
    owner.post("/contacts/import",files={"file":("c.csv",b"name,phone\ntscheck iso,4085550111\n","text/csv")})
    cid=owner.get("/contacts").json(); cl=cid.get("contacts",cid) if isinstance(cid,dict) else cid
    cid=cl[0].get("contact_id") or cl[0].get("id")
    sid=owner.post("/payments/checkout",json={"plan_id":"founding_19","origin_url":"http://localhost:3000"}).json()["session_id"]
    b,_,_=make_owner("isoB")
    assert b.get(f"/files/{fid}/download").status_code in (403,404)
    assert b.delete(f"/files/{fid}").status_code in (403,404)
    assert b.get(f"/contacts/{cid}").status_code in (403,404)
    assert b.get(f"/payments/status/{sid}").status_code in (403,404)
    assert "tscheck isoA" not in b.get("/business").text and "tscheck-iso" not in b.get("/files").text
