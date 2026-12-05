def test_checkout_not_paid_without_payment(owner):
    owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck biz","cell_phone":"(408) 555-0142","website":"mikesplumbing.com","final":True})
    for pid,amt in (("monthly_99",9900),("founding_19",1900)):
        r=owner.post("/payments/checkout",json={"plan_id":pid,"origin_url":"http://localhost:3000"}); assert r.status_code==200,r.text
        j=r.json(); assert "checkout.stripe.com" in j["checkout_url"], j
        sid=j["session_id"]
        st=owner.get(f"/payments/status/{sid}").json(); assert st["payment_status"]!="paid", st
        assert owner.get("/business").json()["plan"].get("status")!="paid"
    r=owner.post("/payments/checkout",json={"plan_id":"monthly_1","origin_url":"http://localhost:3000"}); assert r.status_code in (400,404,422)
    import httpx
    from conftest import BASE
    httpx.post(f"{BASE}/webhook/stripe",json={"type":"checkout.session.completed","data":{"object":{"id":sid,"payment_status":"paid"}}})
    assert owner.get("/business").json()["plan"].get("status")!="paid"
