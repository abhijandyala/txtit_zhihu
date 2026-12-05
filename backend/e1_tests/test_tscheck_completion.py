def test_complete_and_return(owner):
    owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck done","cell_phone":"(408) 555-0142","website":"mikesplumbing.com","final":True})
    owner.post("/contacts/import",files={"file":("c.csv",b"name,phone\ntscheck c,4085550111\n","text/csv")})
    owner.post("/payments/checkout",json={"plan_id":"per_job_10","origin_url":"http://localhost:3000"})
    r=owner.post("/onboarding/complete"); assert r.status_code==200,r.text
    o=owner.get("/onboarding").json()
    assert o["business"]["onboarding_completed_at"] and o["contacts"]["count"]==1 and o["business"]["plan"]["plan_id"]=="per_job_10"
