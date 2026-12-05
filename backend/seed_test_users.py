"""Seed two test owners with long-lived session tokens (preview/testing only). Idempotent."""
import asyncio
from datetime import timedelta
from core import db, now

OWNERS = [
    {"user_id": "user_testownera", "email": "test.owner.a@example.com", "name": "Test Owner A",
     "session_token": "test_session_owner_a_phase1"},
    {"user_id": "user_testownerb", "email": "test.owner.b@example.com", "name": "Test Owner B",
     "session_token": "test_session_owner_b_phase1"},
]


async def main():
    for o in OWNERS:
        await db.users.update_one({"email": o["email"]}, {"$set": {
            "user_id": o["user_id"], "email": o["email"], "name": o["name"], "picture": None, "updated_at": now()},
            "$setOnInsert": {"created_at": now()}}, upsert=True)
        await db.user_sessions.update_one({"session_token": o["session_token"]}, {"$set": {
            "user_id": o["user_id"], "expires_at": now() + timedelta(days=365), "created_at": now()}}, upsert=True)
        print(f"{o['email']} -> session_token={o['session_token']}")


if __name__ == "__main__":
    asyncio.run(main())
