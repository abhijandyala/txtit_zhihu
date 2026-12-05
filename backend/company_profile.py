"""The owner's own company: what they sell and who they want to reach. Discovery scores matches against it."""
from typing import Optional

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
"""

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

    @field_validator(*LIST_FIELDS, mode="before")
    @classmethod
    def _clean_list(cls, v):
        return _items(v)

    @field_validator("company_name", "company_name_zh", "city", "ideal_buyers", mode="before")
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
)


async def get_profile(owner_id: str) -> Optional[Profile]:
    row = await db().fetchrow("SELECT * FROM profiles WHERE owner_id = $1", owner_id)
    if not row:
        return None
    return Profile(**{k: row[k] for k in Profile.model_fields})


async def save_profile(owner_id: str, p: Profile) -> Profile:
    await db().execute(
        """INSERT INTO profiles (owner_id, company_name, company_name_zh, city, products, strengths,
                                 ideal_buyers, target_countries, languages, updated_at)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, now())
           ON CONFLICT (owner_id) DO UPDATE SET
             company_name = EXCLUDED.company_name, company_name_zh = EXCLUDED.company_name_zh,
             city = EXCLUDED.city, products = EXCLUDED.products, strengths = EXCLUDED.strengths,
             ideal_buyers = EXCLUDED.ideal_buyers, target_countries = EXCLUDED.target_countries,
             languages = EXCLUDED.languages, updated_at = now()""",
        owner_id, p.company_name, p.company_name_zh, p.city, p.products, p.strengths,
        p.ideal_buyers, p.target_countries, p.languages,
    )
    return p


async def ensure_demo_profile(owner_id: str) -> None:
    """The demo account always starts with a profile, so discovery works in one click."""
    if await get_profile(owner_id) is None:
        await save_profile(owner_id, DEMO_PROFILE)
