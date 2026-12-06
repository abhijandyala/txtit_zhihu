"""The owner's own company: what they sell and who they want to reach. Discovery scores matches against it."""
import re
from typing import Literal, Optional
from zoneinfo import ZoneInfo, available_timezones

from pydantic import BaseModel, Field, field_validator

from core import db

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    owner_id         TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    company_name     TEXT NOT NULL DEFAULT '',
    company_name_zh  TEXT NOT NULL DEFAULT '',
    city             TEXT NOT NULL DEFAULT '',
    products         JSONB NOT NULL DEFAULT '[]'::jsonb,
    strengths        JSONB NOT NULL DEFAULT '[]'::jsonb,
    ideal_buyers     TEXT NOT NULL DEFAULT '',
    target_countries JSONB NOT NULL DEFAULT '[]'::jsonb,
    languages        JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Phase 3: when the owner can take calls, and how emails are signed
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS timezone    TEXT NOT NULL DEFAULT 'Asia/Shanghai';
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS work_start  TEXT NOT NULL DEFAULT '09:00';
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS work_end    TEXT NOT NULL DEFAULT '21:00';
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS sender_name TEXT NOT NULL DEFAULT '';
-- Phase 5: the app's language for this owner
ALTER TABLE profiles ADD COLUMN IF NOT EXISTS ui_language TEXT NOT NULL DEFAULT 'en';
"""
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_ZONES = available_timezones()

LIST_FIELDS = ("products", "strengths", "target_countries", "languages")


def _items(v) -> list[str]:
    """Accept a list or a comma/newline-separated string; trim, drop blanks and duplicates."""
    if isinstance(v, str):
        v = v.replace("\n", ",").split(",")
    out = []
    for x in v or []:
        x = str(x).strip()
        if x and x not in out:
            out.append(x[:200])
    return out[:30]


class Profile(BaseModel):
    company_name: str = Field("", max_length=160)
    company_name_zh: str = Field("", max_length=80)
    city: str = Field("", max_length=120)
    products: list[str] = []
    strengths: list[str] = []
    ideal_buyers: str = Field("", max_length=1_000)
    target_countries: list[str] = []
    languages: list[str] = []
    timezone: str = "Asia/Shanghai"
    work_start: str = "09:00"  # export teams in China often take evening calls with Europe and the Americas
    work_end: str = "21:00"
    sender_name: str = Field("", max_length=120)
    owner_email: str = Field("", max_length=254)  # where the daily briefing goes (outside test mode)
    daily_briefing: bool = True
    ui_language: Literal["en", "zh"] = "en"

    @field_validator("owner_email")
    @classmethod
    def _email(cls, v):
        v = (v or "").strip()
        if v and not re.match(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}$", v):  # plain addresses only
            raise ValueError("That doesn't look like an email address")
        return v

    @field_validator("timezone")
    @classmethod
    def _zone(cls, v):
        v = (v or "").strip() or "Asia/Shanghai"
        if v not in _ZONES:
            raise ValueError(f"Unknown time zone: {v} (use a name like Asia/Shanghai)")
        return v

    @field_validator("work_start", "work_end")
    @classmethod
    def _time(cls, v):
        v = (v or "").strip()
        if not TIME.match(v):
            raise ValueError("Use 24-hour time like 09:00")
        return v

    @field_validator("work_end")
    @classmethod
    def _after_start(cls, v, info):
        start = info.data.get("work_start")
        if start and v <= start:
            raise ValueError("Work hours must end after they start")
        return v

    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @field_validator(*LIST_FIELDS, mode="before")
    @classmethod
    def _clean_list(cls, v):
        return _items(v)

    @field_validator("company_name", "company_name_zh", "city", "ideal_buyers", "sender_name", mode="before")
    @classmethod
    def _strip(cls, v):
        return (v or "").strip()

    def summary(self) -> str:
        """A short plain-text description for AI prompts."""
        lines = [f"Company: {self.company_name}" + (f" ({self.company_name_zh})" if self.company_name_zh else "")
                 + (f", based in {self.city}" if self.city else "")]
        if self.products:
            lines.append("Sells: " + "; ".join(self.products))
        if self.strengths:
            lines.append("Strengths: " + "; ".join(self.strengths))
        if self.ideal_buyers:
            lines.append("Ideal buyers: " + self.ideal_buyers)
        if self.target_countries:
            lines.append("Target countries: " + ", ".join(self.target_countries))
        return "\n".join(lines)


DEMO_PROFILE = Profile(
    company_name="Shenzhen Brightway Lighting",
    company_name_zh="深圳明途照明",
    city="Shenzhen, China",
    products=["Commercial LED panel lights", "LED downlights", "LED high-bay lights for warehouses",
              "Slim LED panels with warm 2700K options for hotels and restaurants"],
    strengths=["5-year warranty", "CE and RoHS certified", "Minimum order 500 units",
               "30-day lead time", "OEM / private label available"],
    ideal_buyers="Lighting distributors, wholesalers and importers who supply hotels, restaurants, "
                 "shops and offices; electrical contractors for commercial projects.",
    target_countries=["Japan", "Spain", "United Arab Emirates", "Brazil"],
    languages=["Chinese", "English"],
    timezone="Asia/Shanghai",
    work_start="09:00",
    work_end="21:00",
    sender_name="Li Wei, Shenzhen Brightway Lighting",
)


async def get_profile(owner_id: str) -> Optional[Profile]:
    row = await db().fetchrow("SELECT * FROM profiles WHERE owner_id = $1", owner_id)
    if not row:
        return None
    return Profile(**{k: row[k] for k in Profile.model_fields})


async def save_profile(owner_id: str, p: Profile) -> Profile:
    cols = list(Profile.model_fields)
    placeholders = ", ".join(f"${i + 2}" for i in range(len(cols)))
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols)
    await db().execute(
        f"""INSERT INTO profiles (owner_id, {", ".join(cols)}, updated_at) VALUES ($1, {placeholders}, now())
            ON CONFLICT (owner_id) DO UPDATE SET {updates}, updated_at = now()""",
        owner_id, *[getattr(p, c) for c in cols],
    )
    return p


async def ensure_demo_profile(owner_id: str) -> None:
    """The demo account always starts with a profile, so discovery works in one click."""
    current = await get_profile(owner_id)
    if current is None:
        await save_profile(owner_id, DEMO_PROFILE)
    elif not current.sender_name:  # demo profiles made before Phase 3
        await save_profile(owner_id, current.model_copy(update={"sender_name": DEMO_PROFILE.sender_name}))
