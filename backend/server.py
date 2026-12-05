import os
import asyncio
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from core import db, client, logger
import storage
from jev import get_jev_client
import auth_routes
import onboarding_routes
import files_routes
import contacts_routes
import payments_routes

app = FastAPI(
    title="Booked API (Mike's AI Salesperson)",
    version="phase-1",
    description="Phase 1: Google sign-in, onboarding, files, customer CSV, voice, plans and Stripe test payments.",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url=None,
)

for module in (auth_routes, onboarding_routes, files_routes, contacts_routes, payments_routes):
    app.include_router(module.router)


@app.get("/api/health", tags=["meta"])
async def health():
    return {"ok": True}


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ["CORS_ORIGINS"].split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.user_sessions.create_index("session_token", unique=True)
    await db.user_sessions.create_index("user_id")
    await db.user_sessions.create_index("expires_at", expireAfterSeconds=0)
    await db.businesses.create_index("owner_id", unique=True)
    await db.businesses.create_index("business_id", unique=True)
    await db.business_files.create_index([("owner_id", 1), ("is_deleted", 1)])
    await db.business_files.create_index("file_id", unique=True)
    await db.contacts.create_index([("owner_id", 1), ("row_index", 1)])
    await db.contacts.create_index("contact_id", unique=True)
    await db.contact_imports.create_index([("owner_id", 1), ("created_at", -1)])
    await db.flagged_rows.create_index([("owner_id", 1), ("kept", 1), ("row_index", 1)])
    await db.flagged_rows.create_index("flag_id", unique=True)
    await db.payment_transactions.create_index("session_id", unique=True)
    await db.payment_transactions.create_index("owner_id")
    try:
        await asyncio.to_thread(storage.init_storage)
        logger.info("Object storage initialised")
    except Exception as e:
        logger.error(f"Object storage init failed: {e}")


@app.on_event("shutdown")
async def shutdown():
    await get_jev_client().aclose()
    client.close()
