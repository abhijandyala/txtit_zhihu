"""Phase 1 end-to-end backend tests. Hits the deployed public URL."""
import io
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://docs-build.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
A_TOKEN = "test_session_owner_a_phase1"
B_TOKEN = "test_session_owner_b_phase1"


def hdr(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def reset_data():
    """Reset owner A/B onboarding data before and after the module via API calls isn't possible; rely on seed."""
    # Delete via API: there's no reset endpoint, so just proceed - prior script wiped collections.
    yield


# --- Meta / Auth ---------------------------------------------------------

def test_health():
    r = requests.get(f"{API}/health", timeout=10)
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_openapi():
    r = requests.get(f"{API}/openapi.json", timeout=10)
    assert r.status_code == 200
    data = r.json()
    assert "paths" in data and "/api/onboarding" in data["paths"]


def test_me_without_session_401():
    r = requests.get(f"{API}/auth/me", timeout=10)
    assert r.status_code == 401


def test_me_with_bearer():
    r = requests.get(f"{API}/auth/me", headers=hdr(A_TOKEN), timeout=10)
    assert r.status_code == 200
    assert r.json()["email"] == "test.owner.a@example.com"


def test_onboarding_requires_auth():
    r = requests.get(f"{API}/onboarding", timeout=10)
    assert r.status_code == 401


# --- Details validation (JRN-3,4) ---------------------------------------

def test_details_invalid_phone_and_website():
    r = requests.put(f"{API}/business/details", headers=hdr(A_TOKEN),
                     json={"owner_name": "Mike", "business_name": "Mike's Plumbing",
                           "cell_phone": "123", "website": "not a site", "final": True}, timeout=10)
    assert r.status_code == 422
    fields = r.json()["detail"]["fields"]
    assert fields["cell_phone"] == "Enter a valid phone number"
    assert fields["website"] == "Enter a valid website, like mikesplumbing.com"


def test_details_valid_normalizes_website_and_phone():
    r = requests.put(f"{API}/business/details", headers=hdr(A_TOKEN),
                     json={"owner_name": "Mike", "business_name": "Mike's Plumbing",
                           "cell_phone": "(408) 555-0142", "website": "mikesplumbing.com",
                           "final": True}, timeout=10)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["website"] == "https://mikesplumbing.com"
    assert b["cell_phone_e164"] == "+14085550142"
    assert b["details_confirmed"] is True


def test_autosave_non_final_persists():
    r = requests.put(f"{API}/business/details", headers=hdr(A_TOKEN),
                     json={"owner_name": "Mike R", "business_name": "Mike's Plumbing",
                           "cell_phone": "(408) 555-0142", "website": "mikesplumbing.com",
                           "final": False}, timeout=10)
    assert r.status_code == 200
    g = requests.get(f"{API}/business", headers=hdr(A_TOKEN), timeout=10).json()
    assert g["owner_name"] == "Mike R"


# --- Files (JRN-5,6,7) --------------------------------------------------

@pytest.fixture(scope="module")
def uploaded_files():
    return {}


def test_file_upload_pdf(uploaded_files):
    pdf = b"%PDF-1.4\n%EOF\n" + b"0" * 1024
    r = requests.post(f"{API}/files", headers=hdr(A_TOKEN),
                      files={"file": ("price.pdf", pdf, "application/pdf")}, timeout=30)
    assert r.status_code == 201, r.text
    uploaded_files["pdf"] = r.json()["file_id"]


def test_file_upload_jpg(uploaded_files):
    jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 2000 + b"\xff\xd9"
    r = requests.post(f"{API}/files", headers=hdr(A_TOKEN),
                      files={"file": ("photo.jpg", jpg, "image/jpeg")}, timeout=30)
    assert r.status_code == 201, r.text
    uploaded_files["jpg"] = r.json()["file_id"]


def test_file_list_shows_uploaded(uploaded_files):
    r = requests.get(f"{API}/files", headers=hdr(A_TOKEN), timeout=10)
    assert r.status_code == 200
    ids = [f["file_id"] for f in r.json()]
    assert uploaded_files["pdf"] in ids and uploaded_files["jpg"] in ids


def test_file_reject_exe():
    r = requests.post(f"{API}/files", headers=hdr(A_TOKEN),
                      files={"file": ("mal.exe", b"MZ\x00\x00", "application/octet-stream")}, timeout=10)
    assert r.status_code == 400
    assert r.json()["detail"] == "This file type or size isn't supported"


def test_file_reject_oversize():
    big = b"%PDF-1.4\n" + b"0" * (16 * 1024 * 1024)
    r = requests.post(f"{API}/files", headers=hdr(A_TOKEN),
                      files={"file": ("big.pdf", big, "application/pdf")}, timeout=60)
    assert r.status_code == 400
    assert r.json()["detail"] == "This file type or size isn't supported"


def test_file_delete_and_persist(uploaded_files):
    fid = uploaded_files["jpg"]
    r = requests.delete(f"{API}/files/{fid}", headers=hdr(A_TOKEN), timeout=10)
    assert r.status_code == 200
    # Verify not in list
    files = requests.get(f"{API}/files", headers=hdr(A_TOKEN), timeout=10).json()
    assert fid not in [f["file_id"] for f in files]


# --- Contacts / CSV (JRN-8,9,10,11) --------------------------------------

def test_sample_csv_download():
    r = requests.get(f"{API}/contacts/sample.csv", timeout=10)
    assert r.status_code == 200
    assert "name,phone,email" in r.text


def test_csv_import_sample():
    sample = requests.get(f"{API}/contacts/sample.csv", timeout=10).content
    r = requests.post(f"{API}/contacts/import", headers=hdr(A_TOKEN),
                      files={"file": ("sample-customers.csv", sample, "text/csv")}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data["imported"] == 8
    assert len(data["preview"]) == 5


def test_csv_import_skips_rows_missing_contact():
    csv = b"name,phone,email\nAlice,,alice@example.com\nBob,,\nCara,(408) 555-0101,\n"
    r = requests.post(f"{API}/contacts/import", headers=hdr(A_TOKEN),
                      files={"file": ("bad.csv", csv, "text/csv")}, timeout=15)
    assert r.status_code == 200
    data = r.json()
    assert data["imported"] == 2
    assert data["skipped"] == 1


def test_csv_import_no_name_column():
    csv = b"phone,email\n(408) 555-0101,a@b.com\n"
    r = requests.post(f"{API}/contacts/import", headers=hdr(A_TOKEN),
                      files={"file": ("noname.csv", csv, "text/csv")}, timeout=15)
    assert r.status_code == 400
    assert r.json()["detail"] == "We couldn't read this file. Download the sample CSV to see the format."


# --- Voice (JRN-12) ------------------------------------------------------

def test_voice_default_in_onboarding_state():
    r = requests.get(f"{API}/onboarding", headers=hdr(A_TOKEN), timeout=10).json()
    assert len(r["voices"]) >= 4
    # defaults set at business creation
    assert r["business"]["voice_preset_id"] == "friendly_calm"


def test_voice_update_name():
    r = requests.put(f"{API}/business/voice", headers=hdr(A_TOKEN),
                     json={"voice_preset_id": "friendly_calm", "assistant_name": "Jess"}, timeout=10)
    assert r.status_code == 200
    assert r.json()["assistant_name"] == "Jess"
    # Reload
    g = requests.get(f"{API}/business", headers=hdr(A_TOKEN), timeout=10).json()
    assert g["assistant_name"] == "Jess"


# --- Payments (JRN-13..18) -----------------------------------------------

def test_per_job_plan_no_checkout():
    r = requests.post(f"{API}/payments/checkout", headers=hdr(A_TOKEN),
                     json={"plan_id": "per_job_10", "origin_url": BASE_URL}, timeout=20)
    assert r.status_code == 200
    data = r.json()
    assert data["checkout_url"] is None
    assert data["business"]["plan"]["status"] == "active"
    assert data["business"]["plan"]["plan_id"] == "per_job_10"


def test_monthly_plan_opens_stripe_checkout():
    r = requests.post(f"{API}/payments/checkout", headers=hdr(A_TOKEN),
                     json={"plan_id": "monthly_99", "origin_url": BASE_URL}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["checkout_url"] and "stripe.com" in data["checkout_url"]
    assert data["session_id"].startswith("cs_")


def test_checkout_ignores_tampered_amount():
    # extra field "amount" must be ignored (model_config extra="ignore")
    r = requests.post(f"{API}/payments/checkout", headers=hdr(A_TOKEN),
                     json={"plan_id": "founding_19", "origin_url": BASE_URL,
                           "amount": 1}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data["checkout_url"] and "stripe.com" in data["checkout_url"]
    # Lookup the transaction via public URL via our GET status endpoint
    sid = data["session_id"]
    s = requests.get(f"{API}/payments/status/{sid}", headers=hdr(A_TOKEN), timeout=20)
    assert s.status_code == 200
    body = s.json()
    assert body["payment_status"] != "paid"  # unpaid session must not be marked paid


def test_unknown_plan_422():
    r = requests.post(f"{API}/payments/checkout", headers=hdr(A_TOKEN),
                     json={"plan_id": "nope", "origin_url": BASE_URL}, timeout=10)
    assert r.status_code == 422


# --- Isolation (JRN-22 / Q-1) --------------------------------------------

def test_owner_b_cannot_see_owner_a_files():
    # Owner A files
    files = requests.get(f"{API}/files", headers=hdr(A_TOKEN), timeout=10).json()
    if not files:
        pytest.skip("no owner A files to probe")
    fid = files[0]["file_id"]
    r = requests.get(f"{API}/files/{fid}/download", headers=hdr(B_TOKEN), timeout=10)
    assert r.status_code == 404
    r2 = requests.delete(f"{API}/files/{fid}", headers=hdr(B_TOKEN), timeout=10)
    assert r2.status_code == 404


def test_owner_b_cannot_see_owner_a_contacts():
    a = requests.get(f"{API}/contacts", headers=hdr(A_TOKEN), timeout=10).json()
    if not a["contacts"]:
        pytest.skip("no owner A contacts to probe")
    cid = a["contacts"][0]["contact_id"]
    r = requests.get(f"{API}/contacts/{cid}", headers=hdr(B_TOKEN), timeout=10)
    assert r.status_code == 404


def test_owner_b_cannot_see_owner_a_payment_status():
    # Create a pending session for A then try to read as B
    r = requests.post(f"{API}/payments/checkout", headers=hdr(A_TOKEN),
                      json={"plan_id": "founding_19", "origin_url": BASE_URL}, timeout=30)
    sid = r.json()["session_id"]
    s = requests.get(f"{API}/payments/status/{sid}", headers=hdr(B_TOKEN), timeout=10)
    assert s.status_code == 404


def test_owner_b_onboarding_is_isolated():
    r = requests.get(f"{API}/onboarding", headers=hdr(B_TOKEN), timeout=10)
    assert r.status_code == 200
    b = r.json()["business"]
    assert b["owner_id"] == "user_testownerb"
    assert b["business_name"] == ""  # empty, not Mike's
    assert b["owner_name"] == ""


# --- Returning owner (JRN-20,21) ----------------------------------------

def test_returning_owner_sees_saved_state():
    r = requests.get(f"{API}/onboarding", headers=hdr(A_TOKEN), timeout=10).json()
    assert r["business"]["business_name"] == "Mike's Plumbing"
    assert "mikesplumbing.com" in r["business"]["website"]
    assert r["business"]["assistant_name"] == "Jess"
    assert r["contacts"]["count"] >= 1
    assert len(r["files"]) >= 1
