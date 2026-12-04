"""Normalization helpers for names, street addresses, cities, ZIPs and care types.

Matching rule of thumb used across the project:
  * A facility's identity is its physical address. Names change on every
    acquisition/rebrand; the building doesn't move.
  * Names are supporting evidence and decide whether a rename is needed.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

_NON_WORD = re.compile(r"[^a-z0-9\s]")
_SPACES = re.compile(r"\s+")

# ---------------------------------------------------------------- names
NAME_STOPWORDS = {"the", "of", "at", "and", "a", "an", "in", "on"}
NAME_SYNONYMS = {
    "rehab": "rehabilitation",
    "centre": "center",
    "ctr": "center",
    "healthcare": "health care",
    "hlth": "health",
    "nsg": "nursing",
    "mt": "mount",
    "ft": "fort",
}


def _clean(text: str | None) -> str:
    text = (text or "").lower().replace("&", " and ")
    text = text.replace("'", "")
    text = _NON_WORD.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def name_tokens(name: str | None) -> list[str]:
    """Ordered, canonical name tokens ("The Arbors at Bellhaven - Dayton" -> arbors bellhaven dayton)."""
    out: list[str] = []
    for tok in _clean(name).split():
        for part in NAME_SYNONYMS.get(tok, tok).split():
            if part not in NAME_STOPWORDS:
                out.append(part)
    return out


def canonical_name(name: str | None) -> str:
    return " ".join(name_tokens(name))


def names_equivalent(a: str | None, b: str | None) -> bool:
    """True when two names differ only cosmetically (&/and, Centre/Center, of/at, punctuation...)."""
    return sorted(name_tokens(a)) == sorted(name_tokens(b)) and bool(name_tokens(a))


def name_similarity(a: str | None, b: str | None) -> float:
    ta, tb = name_tokens(a), name_tokens(b)
    if not ta or not tb:
        return 0.0
    sa, sb = set(ta), set(tb)
    jaccard = len(sa & sb) / len(sa | sb)
    ratio = SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio()
    return round(max(jaccard, ratio), 3)


# ---------------------------------------------------------------- streets
STREET_WORDS = {
    "street": "st", "str": "st",
    "avenue": "ave", "av": "ave",
    "road": "rd",
    "drive": "dr", "drv": "dr",
    "lane": "ln",
    "boulevard": "blvd",
    "court": "ct",
    "place": "pl",
    "parkway": "pkwy",
    "highway": "hwy",
    "circle": "cir",
    "terrace": "ter",
    "trail": "trl",
    "pike": "pike", "pk": "pike", "pke": "pike",
    "square": "sq",
    "route": "rte",
    "north": "n", "south": "s", "east": "e", "west": "w",
    "northeast": "ne", "northwest": "nw", "southeast": "se", "southwest": "sw",
    "saint": "st",
}
_UNIT = re.compile(r"\b(suite|ste|unit|apt|bldg|building|floor|fl)\b.*$")


def street_key(street: str | None) -> tuple[str, tuple[str, ...]] | None:
    """('3313', ('wilmington', 'pike')) for '3313 Wilmington Pk.' -- None if blank."""
    text = (street or "").lower().replace("#", " unit ")
    text = _UNIT.sub("", _NON_WORD.sub(" ", text))
    tokens = [STREET_WORDS.get(t, t) for t in text.split()]
    if not tokens:
        return None
    number = tokens[0] if tokens[0][:1].isdigit() else ""
    rest = tuple(tokens[1:] if number else tokens)
    return number, rest


def compare_streets(a: str | None, b: str | None) -> str:
    """'exact' | 'fuzzy' | 'mismatch' | 'unknown' (one side blank)."""
    ka, kb = street_key(a), street_key(b)
    if not ka or not kb:
        return "unknown"
    (na, ra), (nb, rb) = ka, kb
    if na and nb and na != nb:
        return "mismatch"
    if ka == kb:
        return "exact"
    sa, sb = set(ra), set(rb)
    overlap = len(sa & sb) / max(1, len(sa | sb))
    ratio = SequenceMatcher(None, " ".join(ra), " ".join(rb)).ratio()
    if na and nb and (overlap >= 0.5 or ratio >= 0.8):
        return "fuzzy"
    return "mismatch" if (na and nb) else "unknown"


# ---------------------------------------------------------------- places / misc
def norm_city(city: str | None) -> str:
    return _clean(city)


def norm_state(state: str | None) -> str:
    return (state or "").strip().upper()[:2]


def zip5(z: str | None) -> str:
    digits = re.sub(r"\D", "", z or "")
    return digits[:5]


def norm_phone(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:]


def parse_money(value) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^0-9.\-]", "", str(value))
    try:
        return float(cleaned) if cleaned not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


def money(value: float) -> str:
    return f"${value:,.0f}"


# ---------------------------------------------------------------- care types
# Website vocabulary -> CRM vocabulary
CARE_TO_CRM = {
    "assisted living": "Assisted Living",
    "memory support": "Memory Care",
    "memory care": "Memory Care",
    "short term rehabilitation and nursing": "Skilled Nursing",
    "short term rehabilitation": "Skilled Nursing",
    "skilled nursing": "Skilled Nursing",
    "rehabilitation and nursing": "Skilled Nursing",
    "independent living": "Independent Living",
}
KNOWN_OFFERINGS = [
    "Short-Term Rehabilitation & Nursing",
    "Assisted Living",
    "Memory Support",
    "Memory Care",
    "Independent Living",
    "Skilled Nursing",
]


def care_to_crm(offering: str) -> str:
    return CARE_TO_CRM.get(_clean(offering), offering.strip())


def primary_crm_care_type(offerings: list[str]) -> str:
    return care_to_crm(offerings[0]) if offerings else ""


def care_compatible(offerings: list[str], crm_type: str | None) -> bool | None:
    if not offerings or not crm_type:
        return None
    return _clean(crm_type) in {_clean(care_to_crm(o)) for o in offerings}
