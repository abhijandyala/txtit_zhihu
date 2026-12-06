"""Per-country facts for outreach: main time zone, business language, and weekend days.

Weekdays follow Python's numbering: Monday = 0 ... Sunday = 6.
The language is what a first business email should be written in. Where English is the normal
business language (the UAE, India, Singapore...), it's English.
"""
from typing import NamedTuple

SAT_SUN = (5, 6)
FRI_SAT = (4, 5)


class Country(NamedTuple):
    name: str
    timezone: str
    language: str  # English name of the language
    lang_code: str
    weekend: tuple[int, ...]


COUNTRIES = [
    Country("Spain", "Europe/Madrid", "Spanish", "es", SAT_SUN),
    Country("Japan", "Asia/Tokyo", "Japanese", "ja", SAT_SUN),
    # The UAE moved its weekend to Saturday-Sunday in 2022 (Friday is a half day).
    Country("United Arab Emirates", "Asia/Dubai", "English", "en", SAT_SUN),
    Country("Brazil", "America/Sao_Paulo", "Portuguese", "pt", SAT_SUN),
    Country("Mexico", "America/Mexico_City", "Spanish", "es", SAT_SUN),
    Country("United States", "America/New_York", "English", "en", SAT_SUN),
    Country("Canada", "America/Toronto", "English", "en", SAT_SUN),
    Country("United Kingdom", "Europe/London", "English", "en", SAT_SUN),
    Country("Germany", "Europe/Berlin", "German", "de", SAT_SUN),
    Country("France", "Europe/Paris", "French", "fr", SAT_SUN),
    Country("Italy", "Europe/Rome", "Italian", "it", SAT_SUN),
    Country("Portugal", "Europe/Lisbon", "Portuguese", "pt", SAT_SUN),
    Country("Netherlands", "Europe/Amsterdam", "Dutch", "nl", SAT_SUN),
    Country("Poland", "Europe/Warsaw", "Polish", "pl", SAT_SUN),
    Country("Turkey", "Europe/Istanbul", "Turkish", "tr", SAT_SUN),
    Country("Saudi Arabia", "Asia/Riyadh", "Arabic", "ar", FRI_SAT),
    Country("Qatar", "Asia/Qatar", "English", "en", FRI_SAT),
    Country("Egypt", "Africa/Cairo", "Arabic", "ar", FRI_SAT),
    Country("India", "Asia/Kolkata", "English", "en", SAT_SUN),
    # Nepal (UTC+5:45) works Sunday-Friday; Saturday is the weekly holiday.
    Country("Nepal", "Asia/Kathmandu", "English", "en", (5,)),
    Country("South Korea", "Asia/Seoul", "Korean", "ko", SAT_SUN),
    Country("Vietnam", "Asia/Ho_Chi_Minh", "Vietnamese", "vi", SAT_SUN),
    Country("Thailand", "Asia/Bangkok", "Thai", "th", SAT_SUN),
    Country("Indonesia", "Asia/Jakarta", "Indonesian", "id", SAT_SUN),
    Country("Malaysia", "Asia/Kuala_Lumpur", "English", "en", SAT_SUN),
    Country("Singapore", "Asia/Singapore", "English", "en", SAT_SUN),
    Country("Philippines", "Asia/Manila", "English", "en", SAT_SUN),
    Country("Australia", "Australia/Sydney", "English", "en", SAT_SUN),
    Country("South Africa", "Africa/Johannesburg", "English", "en", SAT_SUN),
    Country("Nigeria", "Africa/Lagos", "English", "en", SAT_SUN),
    Country("Russia", "Europe/Moscow", "Russian", "ru", SAT_SUN),
    Country("Chile", "America/Santiago", "Spanish", "es", SAT_SUN),
    Country("Colombia", "America/Bogota", "Spanish", "es", SAT_SUN),
    Country("Argentina", "America/Argentina/Buenos_Aires", "Spanish", "es", SAT_SUN),
]

ALIASES = {
    "españa": "Spain", "uae": "United Arab Emirates", "emirates": "United Arab Emirates", "dubai": "United Arab Emirates",
    "brasil": "Brazil", "méxico": "Mexico", "usa": "United States", "us": "United States", "america": "United States",
    "uk": "United Kingdom", "england": "United Kingdom", "great britain": "United Kingdom", "deutschland": "Germany",
    "korea": "South Korea", "ksa": "Saudi Arabia", "holland": "Netherlands", "türkiye": "Turkey",
    "日本": "Japan", "西班牙": "Spain", "阿联酋": "United Arab Emirates", "巴西": "Brazil",
}
_BY_NAME = {c.name.lower(): c for c in COUNTRIES}
DEFAULT = Country("Unknown", "UTC", "English", "en", SAT_SUN)


def country_info(name: str | None) -> Country:
    """Facts for a country name (case-insensitive, common aliases); English/UTC/Sat-Sun if unknown."""
    key = (name or "").strip().lower()
    key = ALIASES.get(key, key).lower()
    return _BY_NAME.get(key, DEFAULT._replace(name=(name or "Unknown").strip() or "Unknown"))
