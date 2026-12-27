"""Match a complete FAQ question among already filtered retrieval candidates."""

import re
from dataclasses import replace

from .types import Hit
from .utils import strip_accents

_HOW = r"(?:lam the nao|lam sao|the nao|nhu the nao|kieu gi|ra sao)"
_ORDER_GUIDE = re.compile(
    r"(?:(?:toi|minh) (?:muon|can) )?"
    rf"(?:(?:huong dan|cach|{_HOW}(?: de)?) )?"
    r"dat (?:mon(?: an)?|do an|hang)(?: online| truc tuyen)?"
    rf"(?: (?:thi )?{_HOW})?"
)


def _question(text: str) -> str:
    folded = " ".join(strip_accents(text).split()).strip(" .?!")
    return folded.removesuffix(" tren shop meal")


def exact_faq(query: str, hits: list[Hit]) -> Hit | None:
    """Require a unique match. Keep qualifiers such as delivery time or cancellation."""
    question = _question(query)
    if len(question.split()) < 3:
        return None
    guide = _ORDER_GUIDE.fullmatch(question)
    matches = []
    for hit in hits:
        if hit.content_type != "FAQ" or not hit.text.strip():
            continue
        title = _question(hit.title)
        aliases = hit.payload.get("faq_aliases") or []
        alias_match = isinstance(aliases, list) and any(
            isinstance(alias, str) and _question(alias) == question for alias in aliases
        )
        if title == question or alias_match or (guide and _ORDER_GUIDE.fullmatch(title)):
            matches.append(hit)
    return replace(matches[0], exact_faq_match=True) if len(matches) == 1 else None
