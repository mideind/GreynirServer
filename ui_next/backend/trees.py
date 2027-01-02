"""Full parse trees, with the names that phrases have in Greynir's own grammar"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import re

from reynir.fastparser import ParseForestFlattener
from reynir.simpletree import _DEFAULT_NT_MAP

from db import SessionContext
from tree.util import TreeUtility

from .common import cached
from .documents import PARSE_LOCK, build_tree, leaves, parsed_token, sentence


# Most nonterminals are left out of simplified trees, but their names tell what they are
# built around. The first pattern that matches counts.
FAMILIES = [
    ("NP-PRD", r"(Nl)?Sagnfylling"),
    ("ADVP", r"SagnInnskot|Tímaliður|DagVísir|VísiDagsetning"),
    ("VP", r"(Og|Nh|Hj|Hrein|Ein|EinVeik|Stök|Lepp|Veik)?(Sögn|Sagn)|So(_|[A-Z])|LhÞt|NhRuna"),
    ("ADVP", r".*(Atv|atvik)"),
    ("PP", r"(Og|Punktur|Magn)?Fs"),
    ("NP", r"(Og|Komma)?Nl|EfLiður|Fyrirbæri|Manneskja|Manns|.*([Ss]ér|[Ff]or)nafn|Pfn"),
    ("ADJP", r"(Og|Stakt)?Lo([A-ZÞÁÉÍÓÚÝÆÖ_]|$)"),
]


def simple_tag(name: str) -> str:
    """The kind of phrase that a nonterminal such as NlFrumlag_nf_et_p3 is, by the
    tags of simplified trees, or an empty string if it isn't any of those"""
    base = name.split("_")[0].rstrip("?*+")
    tag = _DEFAULT_NT_MAP.get(base)
    if tag:
        # Some become two phrases, one inside the other
        return tag if isinstance(tag, str) else tag[-1]
    return next((t for t, pattern in FAMILIES if re.match(pattern, base)), "")


def full_phrase(node: Any, counter: List[int]) -> Any:
    """The same form as in documents.build_tree(), but with nothing left out, and
    with the parser's score for each phrase"""
    if not node.is_nonterminal:
        counter[0] += 1
        return counter[0] - 1
    first = counter[0]
    children = [full_phrase(c, counter) for c in node.children or []]
    if counter[0] == first:
        # Nothing in the text corresponds to this phrase
        return None
    return dict(
        tag=simple_tag(node.p.name),
        name=node.p.name,
        score=node.score,
        first=first,
        last=counter[0] - 1,
        children=[c for c in children if c is not None],
    )


@cached(1800)
def grammar_tree(txt: str) -> Optional[Dict[str, Any]]:
    """Parse a single sentence again, since full trees are not stored. The parser may
    split it into other tokens than those in the article, so they come along."""
    with PARSE_LOCK, SessionContext(read_only=True) as session:
        simple, full, stats = TreeUtility.parse_text_with_full_tree(session, txt)
        if simple is None or full is None:
            return None
        root = ParseForestFlattener.flatten(full)
    counter = [0]
    tree = full_phrase(root, counter)
    tokens = [parsed_token(leaf) for leaf in leaves(simple)]  # type: ignore
    if tree is None or counter[0] != len(tokens):
        return None
    return dict(
        sentence=sentence(
            tokens, build_tree(simple, lambda nd: nd.get("p"), lambda nd: nd.get("i"), [0])
        ),
        tree=tree,
        combinations=stats["num_combinations"],
    )
