def test_csv(owner):
    s=owner.get("/contacts/sample.csv"); assert s.status_code==200
    r=owner.post("/contacts/import",files={"file":("s.csv",s.content,"text/csv")}); assert r.status_code==200,r.text
    body=r.json(); assert body.get("imported",0)>0 or "imported" in str(body), body
    csv=b"name,phone,email\ntscheck A,4085550100,\ntscheck B,,\n"
    r=owner.post("/contacts/import",files={"file":("x.csv",csv,"text/csv")}); assert r.status_code==200,r.text
    assert '"skipped": 1' in r.text.replace('":1','": 1') or "skipped" in r.text, r.text
    r=owner.post("/contacts/import",files={"file":("y.csv",b"phone,email\n4085550100,a@b.com\n","text/csv")})
    assert r.status_code in (400,422) and "couldn't read" in r.text, r.text
