def test_details(owner):
    r = owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck biz","cell_phone":"123","website":"mikesplumbing.com","final":True})
    assert r.status_code in (400,422), r.text
    r = owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck biz","cell_phone":"(408) 555-0142","website":"not a site","final":True})
    assert r.status_code in (400,422), r.text
    r = owner.put("/business/details", json={"owner_name":"Mike","business_name":"tscheck biz","cell_phone":"(408) 555-0142","website":"mikesplumbing.com","final":True})
    assert r.status_code == 200, r.text
    assert owner.get("/business").json()["website"] == "https://mikesplumbing.com"
