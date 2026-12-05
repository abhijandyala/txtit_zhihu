"""Create/reset tscheck browser owners (fixed tokens). Run before re-running browser checks."""
import datetime
from conftest import _db
now=datetime.datetime.now(datetime.timezone.utc)
for s in ["landing","details","files","csv","voiceplan","stripe","complete","iso"]:
    uid=f"tscheck-browser-{s}"; tok=f"tscheck-browser-tok-{s}"
    for c in ['businesses','business_files','contacts','contact_imports','payment_transactions']: _db[c].delete_many({"owner_id":uid})
    _db.users.update_one({"user_id":uid},{"$set":{"user_id":uid,"email":f"{uid}@example.com","name":"TS "+s,"picture":None,"created_at":now,"updated_at":now}},upsert=True)
    _db.user_sessions.update_one({"session_token":tok},{"$set":{"user_id":uid,"expires_at":now+datetime.timedelta(days=30),"created_at":now}},upsert=True)
print("ok")
