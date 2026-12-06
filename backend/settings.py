"""All configuration comes from backend/.env (see .env.example).

Import `settings` anywhere. Keys a feature needs are checked when that feature is used:
`settings.require("OPENAI_API_KEY")` raises a clear error naming every missing key.
"""
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ENV_FILE = Path(__file__).parent / ".env"
load_dotenv(ENV_FILE)

# Needed for the server to start at all.
REQUIRED_AT_START = ("DATABASE_URL",)


class MissingSettings(RuntimeError):
    pass


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


class Settings:
    @property
    def database_url(self) -> str:
        return _get("DATABASE_URL")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in _get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

    @property
    def cookie_secure(self) -> bool:
        return _get("COOKIE_SECURE", "false").lower() == "true"

    # Service keys, read when the feature that needs them runs.
    @property
    def openai_api_key(self) -> str:
        return _get("OPENAI_API_KEY")

    @property
    def zhihu_access_secret(self) -> str:
        return _get("ZHIHU_ACCESS_SECRET")

    @property
    def twilio_account_sid(self) -> str:
        return _get("TWILIO_ACCOUNT_SID")

    @property
    def twilio_auth_token(self) -> str:
        return _get("TWILIO_AUTH_TOKEN")

    @property
    def twilio_phone_number(self) -> str:
        return _get("TWILIO_PHONE_NUMBER")

    @property
    def resend_api_key(self) -> str:
        return _get("RESEND_API_KEY")

    # Where each service lives. Unset = the real service. Tests point them at a dead or slow address to rehearse
    # outages (QA card 7.32); production never sets them.
    @property
    def openai_base_url(self) -> str:
        return _get("OPENAI_BASE_URL").rstrip("/")

    @property
    def openai_realtime_url(self) -> str:
        return _get("OPENAI_REALTIME_URL", "wss://api.openai.com/v1/realtime").rstrip("/")

    @property
    def resend_api_base(self) -> str:
        return _get("RESEND_API_BASE", "https://api.resend.com").rstrip("/")

    @property
    def twilio_api_base(self) -> str:
        return _get("TWILIO_API_BASE", "https://api.twilio.com").rstrip("/")

    @property
    def email_from(self) -> str:
        return _get("EMAIL_FROM")

    # Outreach (Phase 3). Test mode is ON unless explicitly turned off: every email then goes to
    # OUTREACH_TEST_TO (the owner's own inbox), never to the real contact.
    @property
    def outreach_test_mode(self) -> bool:
        return _get("OUTREACH_TEST_MODE", "true").lower() != "false"

    @property
    def outreach_dry_run(self) -> bool:
        """Development only: approved emails go through every rule and are recorded as sent, but nothing is delivered."""
        return _get("OUTREACH_DRY_RUN", "false").lower() == "true"

    @property
    def outreach_test_to(self) -> str:
        return _get("OUTREACH_TEST_TO")

    @property
    def resend_inbound_domain(self) -> str:
        return _get("RESEND_INBOUND_DOMAIN").lstrip("@")

    @property
    def outreach_daily_limit(self) -> int:
        try:
            return max(1, int(_get("OUTREACH_DAILY_LIMIT", "20")))
        except ValueError:
            return 20

    # Calls (Phase 4). Test mode for calls follows OUTREACH_TEST_MODE: phone calls then ring
    # CALL_TEST_TO (the owner's own phone), never the contact.
    @property
    def call_test_mode(self) -> bool:
        return self.outreach_test_mode

    @property
    def public_base_url(self) -> str:
        """The https URL Twilio reaches the backend on (the tunnel during development).
        Read fresh from backend/.env when not set in the environment, so scripts/tunnel.sh can change it
        without a restart."""
        return (_get("PUBLIC_BASE_URL") or (dotenv_values(ENV_FILE).get("PUBLIC_BASE_URL") or "").strip()).rstrip("/")

    @property
    def call_model(self) -> str:
        return _get("CALL_MODEL", "gpt-realtime-2.1")

    @property
    def call_voice(self) -> str:
        return _get("CALL_VOICE", "marin")

    @property
    def call_test_to(self) -> str:
        return _get("CALL_TEST_TO")

    @property
    def call_max_minutes(self) -> int:
        try:
            return min(60, max(1, int(_get("CALL_MAX_MINUTES", "10"))))
        except ValueError:
            return 10

    # Demo safety (Phase 5): estimated OpenAI spend per day for all Try demo visitors together, and whether the
    # shared test demo account may be signed into (set ALLOW_SHARED_DEMO=false on the public server).
    @property
    def demo_daily_usd(self) -> float:
        try:
            return max(0.0, float(_get("DEMO_DAILY_USD", "20")))
        except ValueError:
            return 20.0

    @property
    def allow_shared_demo(self) -> bool:
        return _get("ALLOW_SHARED_DEMO", "true").lower() != "false"

    def require(self, *names: str) -> None:
        missing = [n for n in names if not _get(n)]
        if missing:
            raise MissingSettings(
                f"Missing setting{'s' if len(missing) > 1 else ''} in backend/.env: {', '.join(missing)}. "
                "See backend/.env.example for where to get each one."
            )

    def check_startup(self) -> None:
        self.require(*REQUIRED_AT_START)


settings = Settings()
