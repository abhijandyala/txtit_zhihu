import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware

from core import init_db, close_db
from settings import settings
import auth_routes
import playbook_routes
import profile_routes
import discover_routes
import outreach_routes
import calls_routes
import today_routes
import demo_routes


logger = logging.getLogger("bridge")
LOOPS: dict[str, asyncio.Task] = {}  # the background loops, for /api/health


async def _stuck_calls_forever() -> None:
    from calls.browser import fail_stuck
    while True:
        await asyncio.sleep(60)
        try:
            await fail_stuck()
        except Exception:  # one bad pass (e.g. the database restarting) never stops the loop
            logger.exception("stuck call check failed")


async def _sweep_guests_forever() -> None:
    import demo
    while True:
        try:
            await demo.sweep_guests()
        except Exception:  # never stop the server over cleanup
            logger.exception("demo guest cleanup failed")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    from outreach.inbox import poll_forever
    inbox = asyncio.create_task(poll_forever())  # checks Resend for replies every 30 s
    from owner.digest import digest_forever
    digest = asyncio.create_task(digest_forever())  # the daily briefing email at each owner's work_start
    sweep = asyncio.create_task(_sweep_guests_forever())  # demo guest accounts live 24 hours
    stuck = asyncio.create_task(_stuck_calls_forever())  # browser calls that never connected -> failed
    LOOPS.update({"inbox": inbox, "digest": digest, "guest_sweep": sweep, "stuck_calls": stuck})
    import demo
    warm = asyncio.create_task(demo.warm_up())  # the first visitor's Today opens in a second, not ten
    yield
    stuck.cancel()
    warm.cancel()
    inbox.cancel()
    digest.cancel()
    sweep.cancel()
    await close_db()


app = FastAPI(
    title="Bridge API",
    version="phase-0",
    description="Bridge: an AI agent that finds, emails, schedules and calls overseas contacts, and learns from every call.",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url=None,
    lifespan=lifespan,
)

app.include_router(auth_routes.router)
app.include_router(playbook_routes.router)
app.include_router(profile_routes.router)
app.include_router(discover_routes.router)
app.include_router(outreach_routes.router)
app.include_router(calls_routes.router)
app.include_router(today_routes.router)
app.include_router(demo_routes.router)


@app.get("/api/health", tags=["meta"])
async def health():
    # the background loops: each must still be running (a loop that died would quietly stop replies, digests…)
    return {"ok": True, "loops": {k: not t.done() for k, t in LOOPS.items()}}


@app.exception_handler(Exception)
async def friendly_errors(request: Request, exc: Exception):
    """An outage (OpenAI unreachable, the database restarting) answers with a clear message, never a bare 500 page."""
    import ai
    if isinstance(exc, ai.AIUnavailable):
        return JSONResponse({"detail": str(exc)}, status_code=503)
    if isinstance(exc, ai.AIError):
        return JSONResponse({"detail": "The AI couldn't give a usable answer this time. Please try again."}, status_code=502)
    import asyncpg
    if isinstance(exc, (asyncpg.PostgresConnectionError, asyncpg.InterfaceError, ConnectionError, OSError)):
        logger.warning(f"{request.url.path}: database unavailable: {type(exc).__name__}: {exc}")
        return JSONResponse({"detail": "The database is restarting. Please try again in a moment."}, status_code=503)
    logger.exception(f"{request.method} {request.url.path} failed")
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)


MAX_BODY = 1_000_000  # no request needs more than 1 MB (the biggest is a pasted conversation, capped at 60k characters)
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def guard_requests(request: Request, call_next):
    """Refuse oversized bodies (413) and cross-site writes: a state-changing request from a page on another origin
    (CSRF) is refused even if the browser sent the cookie. Twilio's webhooks carry no Origin and are signed."""
    size = request.headers.get("content-length")
    if size and size.isdigit() and int(size) > MAX_BODY:
        return JSONResponse({"detail": "That request is too large."}, status_code=413)
    if request.method in UNSAFE:
        origin = request.headers.get("origin")
        if not origin and request.headers.get("referer"):
            from urllib.parse import urlsplit
            r = urlsplit(request.headers["referer"])
            origin = f"{r.scheme}://{r.netloc}"
        if origin and origin != "null" and origin not in settings.cors_origins:
            return JSONResponse({"detail": "Cross-site request refused."}, status_code=403)
        if origin == "null":
            return JSONResponse({"detail": "Cross-site request refused."}, status_code=403)
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Limit-Kind", "X-Call-Rule"],  # a download's file name; which demo limit was hit
)
