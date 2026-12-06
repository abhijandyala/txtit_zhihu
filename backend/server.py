import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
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


async def _stuck_calls_forever() -> None:
    from calls.browser import fail_stuck
    while True:
        await asyncio.sleep(60)
        try:
            await fail_stuck()
        except Exception as e:
            print(f"stuck call check failed: {e}")


async def _sweep_guests_forever() -> None:
    import demo
    while True:
        try:
            await demo.sweep_guests()
        except Exception as e:  # never stop the server over cleanup
            print(f"demo guest cleanup failed: {e}")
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
    yield
    stuck.cancel()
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
    return {"ok": True}


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],  # lets the page read a download's file name
)
