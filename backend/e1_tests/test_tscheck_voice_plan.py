def test_voice_and_perjob(owner):
    owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck biz","cell_phone":"(408) 555-0142","website":"mikesplumbing.com","final":True})
    b=owner.get("/business").json(); assert b.get("voice_preset_id")=="friendly_calm" and b.get("assistant_name")=="Ava", b
    r=owner.put("/business/voice",json={"voice_preset_id":"warm_southern","assistant_name":"Sam"}); assert r.status_code==200,r.text
    b=owner.get("/business").json(); assert b["assistant_name"]=="Sam" and b["voice_preset_id"]=="warm_southern"
    r=owner.post("/payments/checkout",json={"plan_id":"per_job_10","origin_url":"http://localhost:3000"}); assert r.status_code==200,r.text
    assert not str(r.json().get("checkout_url") or "").startswith("https://checkout"), r.text
    assert owner.get("/business").json()["plan"]["plan_id"]=="per_job_10"
