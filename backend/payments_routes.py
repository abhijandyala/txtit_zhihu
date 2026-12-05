import os
import json
import asyncio
from urllib.parse import urlsplit
import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from core import db, get_current_user, now_iso, logger
from models import CheckoutIn
from catalog import PLANS
from business import get_business, update_business

router = APIRouter(prefix="/api", tags=["payments"])
stripe.api_key = os.environ["STRIPE_API_KEY"]
if "sk_test_emergent" in stripe.api_key:
    stripe.api_base = "https://integrations.emergentagent.com/stripe"


def _origin(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise HTTPException(status_code=422, detail="Invalid origin")
    return f"{parts.scheme}://{parts.netloc}"


def _cents(amount: float) -> int:
    return int(round(amount * 100))


async def _apply_session(session_id: str) -> dict:
    """Re-reads the Checkout session from Stripe and marks Paid only if Stripe says so and it matches our record."""
    txn = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not txn:
        raise HTTPException(status_code=404, detail="Payment not found")
    if txn["payment_status"] == "paid":
        return txn
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    meta = dict(s.metadata or {})
    matches = (s.amount_total == txn["amount_cents"] and (s.currency or "").lower() == txn["currency"]
               and meta.get("owner_id") == txn["owner_id"] and meta.get("plan_id") == txn["plan_id"])
    update = {"status": s.status, "stripe_payment_status": s.payment_status, "updated_at": now_iso()}
    if s.payment_status == "paid" and s.status == "complete" and matches:
        update.update({"payment_status": "paid", "paid_at": now_iso(),
                       "stripe_subscription_id": s.subscription, "stripe_payment_intent_id": s.payment_intent})
    elif s.payment_status == "paid" and not matches:
        logger.error(f"Stripe session {session_id} paid but does not match transaction record")
        update["payment_status"] = "mismatch"
    elif s.status == "expired":
        update["payment_status"] = "expired"
    await db.payment_transactions.update_one({"session_id": session_id, "payment_status": {"$ne": "paid"}},
                                             {"$set": update})
    txn = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if txn["payment_status"] == "paid":
        await db.businesses.update_one(
            {"owner_id": txn["owner_id"], "plan.stripe_session_id": session_id},
            {"$set": {"plan.status": "paid", "plan.paid_at": txn["paid_at"], "updated_at": now_iso()}})
    return txn


def _public_txn(t: dict) -> dict:
    return {k: t.get(k) for k in ("session_id", "plan_id", "status", "payment_status")}


@router.post("/payments/checkout", summary="Pick a plan. Paid plans return a Stripe Checkout URL; prices are server-side only")
async def create_checkout(body: CheckoutIn, request: Request, user=Depends(get_current_user)):
    plan = PLANS.get(body.plan_id)
    if not plan:
        raise HTTPException(status_code=422, detail="Unknown plan")
    business = await get_business(user)
    if plan["mode"] is None:
        updated = await update_business(user["user_id"], {"plan": {
            "plan_id": plan["id"], "label": plan["label"], "status": "active", "stripe_session_id": None,
            "paid_at": None, "activated_at": now_iso()}})
        return {"checkout_url": None, "business": updated}

    origin = _origin(body.origin_url)
    price_data = {"currency": plan["currency"], "unit_amount": _cents(plan["amount"]),
                  "product_data": {"name": plan["label"]}}
    if plan["interval"]:
        price_data["recurring"] = {"interval": plan["interval"]}
    webhook_url = f"{str(request.base_url).rstrip('/')}/api/webhook/stripe"
    metadata = {"owner_id": user["user_id"], "business_id": business["business_id"], "plan_id": plan["id"],
                "webhook_url": webhook_url}
    try:
        session = await asyncio.to_thread(
            stripe.checkout.Session.create,
            mode=plan["mode"], line_items=[{"price_data": price_data, "quantity": 1}],
            payment_method_types=["card"], customer_email=user["email"], client_reference_id=user["user_id"],
            success_url=f"{origin}/onboarding?payment=success&session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{origin}/onboarding?payment=cancelled",
            metadata=metadata,
            **({"subscription_data": {"metadata": metadata}} if plan["mode"] == "subscription" else {}),
        )
    except stripe.error.StripeError as e:
        logger.error(f"Stripe checkout create failed: {e}")
        raise HTTPException(status_code=502, detail="We couldn't open checkout. Please try again.")
    ts = now_iso()
    await db.payment_transactions.insert_one({
        "session_id": session.id, "owner_id": user["user_id"], "business_id": business["business_id"],
        "plan_id": plan["id"], "amount": plan["amount"], "amount_cents": _cents(plan["amount"]),
        "currency": plan["currency"], "mode": plan["mode"], "status": "initiated", "payment_status": "pending",
        "created_at": ts, "updated_at": ts,
    })
    await update_business(user["user_id"], {"plan": {
        "plan_id": plan["id"], "label": plan["label"], "status": "pending", "stripe_session_id": session.id,
        "paid_at": None, "activated_at": None}})
    return {"checkout_url": session.url, "session_id": session.id}


@router.get("/payments/status/{session_id}", summary="Verify a Checkout session with Stripe (owner only)")
async def payment_status(session_id: str, user=Depends(get_current_user)):
    txn = await db.payment_transactions.find_one({"session_id": session_id, "owner_id": user["user_id"]}, {"_id": 0})
    if not txn:
        raise HTTPException(status_code=404, detail="Payment not found")
    try:
        txn = await _apply_session(session_id)
    except stripe.error.StripeError as e:
        logger.warning(f"Stripe status check failed: {e}")
    return {**_public_txn(txn), "business": await get_business(user)}


@router.post("/payments/refresh", summary="Re-check the current plan's checkout; marks it 'not completed' if unpaid")
async def refresh_payment(user=Depends(get_current_user)):
    business = await get_business(user)
    plan = business["plan"]
    if plan["status"] in ("pending", "not_completed") and plan.get("stripe_session_id"):
        try:
            txn = await _apply_session(plan["stripe_session_id"])
        except stripe.error.StripeError as e:
            logger.warning(f"Stripe refresh failed: {e}")
            txn = {"payment_status": "pending"}
        if txn["payment_status"] != "paid":
            await db.businesses.update_one({"owner_id": user["user_id"], "plan.status": "pending"},
                                           {"$set": {"plan.status": "not_completed", "updated_at": now_iso()}})
    return await get_business(user)


@router.post("/webhook/stripe", summary="Stripe webhook; every event is re-verified against Stripe")
async def stripe_webhook(request: Request):
    try:
        event = json.loads(await request.body())
        obj = event["data"]["object"]
        event_type = event["type"]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid payload")
    if event_type.startswith("checkout.session.") and isinstance(obj.get("id"), str):
        try:
            await _apply_session(obj["id"])
        except HTTPException:
            pass
        except stripe.error.StripeError as e:
            logger.warning(f"Webhook verification failed: {e}")
    return {"received": True}
