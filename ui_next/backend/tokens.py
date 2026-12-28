"""Greynir's stored tokens: how they are spaced, and how the client sees them"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .common import clean
from .inflection import is_indexed

NO_SPACE_BEFORE = set(".,;:!?)]}“”…%‰'’") | {"..."}
NO_SPACE_AFTER = set("([{„‚")
NO_SPACE_AROUND = {"/", "\\"}


def spacing(tokens: List[Dict[str, Any]]) -> List[bool]:
    """For each token, should it be preceded by a space?"""
    out: List[bool] = []
    prev: Optional[str] = None
    quote_open = False
    for t in tokens:
        x = t.get("x", "")
        sp = prev is not None
        if x == '"':
            sp = sp and not quote_open
            quote_open = not quote_open
            x = "„" if quote_open else "“"
        elif x in NO_SPACE_BEFORE or x in NO_SPACE_AROUND:
            sp = False
        if prev is not None and (prev in NO_SPACE_AFTER or prev in NO_SPACE_AROUND):
            sp = False
        out.append(sp)
        prev = x
    return out


def plain(tokens: List[Dict[str, Any]]) -> str:
    return clean(
        "".join(
            (" " if s else "") + t.get("x", "") for t, s in zip(tokens, spacing(tokens))
        )
    )


# BÍN categories (hluti) that denote places
PLACE_FL = {"lönd", "þor", "örn", "göt", "borg", "heö"}

# Token kinds, by the numbers that the tokenizer gives them
KINDS = [
    "", "PUNCTUATION", "TIME", "DATE", "YEAR", "NUMBER", "WORD", "TELNO", "PERCENT",
    "URL", "ORDINAL", "TIMESTAMP", "CURRENCY", "AMOUNT", "PERSON", "EMAIL", "ENTITY",
    "UNKNOWN", "DATEABS", "DATEREL", "TIMESTAMPABS", "TIMESTAMPREL", "MEASUREMENT",
    "NUMWLETTER", "DOMAIN", "HASHTAG", "MOLECULE", "SSN", "USERNAME", "SERIALNUMBER",
    "COMPANY",
]  # fmt: skip


def kind_name(k: int) -> str:
    return KINDS[k] if 0 < k < len(KINDS) else "UNKNOWN"


def public_token(t: Dict[str, Any], space_before: bool) -> Dict[str, Any]:
    """The compact stored token, in the form that the API promises. Fields
    that don't apply are left out, as there are many tokens in an article."""
    out: Dict[str, Any] = dict(
        text=t.get("x", "").replace("\xad", ""), kind=kind_name(t.get("k", 6))
    )
    if space_before:
        out["spaceBefore"] = True
    if t.get("a") or t.get("t"):
        out["terminal"] = t.get("a") or t.get("t")
    if t.get("v") is not None:
        out["value"] = t["v"]
    m = t.get("m")
    if m and m[0] and m[1]:
        out["word"] = dict(lemma=m[0], category=m[1], tag=m[3] or "")
        if m[2] in PLACE_FL and m[0][:1].isupper():
            out["isPlace"] = True
        if is_indexed(m[0], m[1]):
            out["inNews"] = True
    return out


def public_tokens(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [public_token(t, s) for t, s in zip(tokens, spacing(tokens))]
