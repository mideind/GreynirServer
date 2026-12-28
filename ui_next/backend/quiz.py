"""A quiz on the four cases, made from today's news"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import random
import re
from collections import defaultdict

from .common import BIN
from .documents import article_document
from .feed import feed

GENDERS = ("kk", "kvk", "hk")
CASES = {"nf", "þf", "þgf", "ef"}

# Prepositions that only ever govern a single case
FIXED_PREP = {
    "um": "þf", "gegnum": "þf", "umfram": "þf", "kringum": "þf",
    "frá": "þgf", "af": "þgf", "úr": "þgf", "hjá": "þgf", "að": "þgf", "gegn": "þgf",
    "til": "ef", "án": "ef", "vegna": "ef", "milli": "ef", "meðal": "ef",
}  # fmt: skip


def case_is_certain(tokens: List[Dict[str, Any]], ix: int, case: str) -> bool:
    """The parser sometimes picks the wrong case where the word form allows
    several ("kemur fram í tilkynningu"). A quiz must not mark a right answer
    as wrong, so only ask when the form, or the preposition right before it,
    leaves no doubt."""
    _, ms = BIN.lookup(tokens[ix]["text"], at_sentence_start=ix == 0)
    cases = {
        c.lower()
        for m in ms
        if m.ofl in GENDERS
        for c in re.findall(r"^(NF|ÞF|ÞGF|EF)", m.mark)
    }
    if cases == {case}:
        return True
    prev = tokens[ix - 1] if ix else {}
    return (
        prev.get("word", {}).get("category") == "fs"
        and FIXED_PREP.get(prev["text"].lower()) == case
    )


def quiz_question() -> Optional[Dict[str, Any]]:
    """A short sentence with one noun to determine the case of"""
    items = feed("", "", "", "")["items"]
    for item in random.sample(items, min(12, len(items))):
        doc = article_document(item["id"])
        if not doc:
            continue
        candidates: Dict[str, List[Tuple[Any, int]]] = defaultdict(list)
        for sent in (s for pg in doc["paragraphs"] for s in pg):
            tokens = sent["tokens"]
            if not sent["tree"] or not 6 <= len(tokens) <= 18:
                continue
            for ix, t in enumerate(tokens):
                if t.get("word", {}).get("category") in GENDERS:
                    case = set(t.get("terminal", "").split("_")) & CASES
                    if len(case) == 1 and case_is_certain(tokens, ix, min(case)):
                        candidates[case.pop()].append((sent, ix))
        if len(candidates) < 2:
            continue
        # Choose the case first: otherwise the nominative would dominate
        answer = random.choice(sorted(candidates))
        sent, ix = random.choice(candidates[answer])
        return dict(sentence=sent, token=ix, answer=answer, article=item)
    return None
