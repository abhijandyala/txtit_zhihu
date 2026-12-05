import uuid, datetime, httpx, pytest
from pymongo import MongoClient
import os
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
BASE = "http://localhost:8001/api"
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

def make_owner(slug):
    sfx = uuid.uuid4().hex[:8]
    uid = f"tscheck-{slug}-{sfx}"
    tok = f"tscheck-tok-{slug}-{sfx}"
    now = datetime.datetime.now(datetime.timezone.utc)
    _db.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "TS Check", "picture": None, "created_at": now, "updated_at": now})
    _db.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + datetime.timedelta(days=2), "created_at": now})
    return httpx.Client(base_url=BASE, headers={"Authorization": f"Bearer {tok}"}, timeout=60), uid, tok

@pytest.fixture
def owner(request):
    c, uid, tok = make_owner(request.node.name[:12].replace("_", ""))
    yield c
    c.close()
