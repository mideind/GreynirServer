"""Texts with their tokens and trees: stored articles, and text typed in by users"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import json
import threading

from reynir.simpletree import _DEFAULT_ID_MAP

from db import SessionContext
from tree import Tree
from tree.util import TreeUtility

from .common import cached, clean, iso, rows
from .feed import make_items
from .tokens import KINDS, public_tokens

# The parser is CPU-bound and shares grammar state: one text at a time
PARSE_LOCK = threading.Lock()

# Nonterminals that only repeat what the word class already says
SKIP_NT = {"P", "C", "TO"}
# The locales that summaries are stored under, and what the API calls them
SUMMARY_LANGUAGES = {"is_IS": "is", "en_US": "en", "pl_PL": "pl"}

KIND_NUM = {name: num for num, name in enumerate(KINDS) if name}


def nt_name(tag: str) -> str:
    return _DEFAULT_ID_MAP.get(tag, {}).get("name", tag)


def build_tree(node: Any, kids: Any, tag: Any, counter: List[int]) -> Any:
    """Reduce a parse tree to nested {tag, name, first, last, children}, where
    first and last are token indices and a leaf is just its token index"""
    children = kids(node)
    if not children:
        counter[0] += 1
        return counter[0] - 1
    start = counter[0]
    out = [build_tree(c, kids, tag, counter) for c in children]
    t = tag(node)
    if t in SKIP_NT and len(out) == 1:
        return out[0]
    return dict(tag=t, name=nt_name(t), first=start, last=counter[0] - 1, children=out)


def simple_tree(node: Any, length: int) -> Optional[Dict[str, Any]]:
    """The tree of a stored sentence, or None if it doesn't line up with its words"""
    counter = [0]
    t = build_tree(
        node,
        lambda nd: [] if nd.is_terminal else list(nd.children),
        lambda nd: nd.tag,
        counter,
    )
    return t if counter[0] == length and isinstance(t, dict) else None


def sentence(tokens: List[Dict[str, Any]], tree: Optional[Any]) -> Dict[str, Any]:
    return dict(tokens=public_tokens(tokens), tree=tree)


def has_article(aid: str) -> bool:
    """Whether article() has anything to show, without the work of preparing it"""
    return bool(
        rows(
            """select 1 from articles a join roots r on r.id=a.root_id
            where a.id = cast(:i as uuid) and r.visible and a.tokens > ''""",
            i=aid,
        )
    )


def id_of_url(url: str) -> Optional[str]:
    """The id of the article that was fetched from the given address, if any"""
    found = rows("select id from articles where url=:u", u=url)
    return str(found[0].id) if found else None


@cached(1800)
def article_document(aid: str) -> Optional[Dict[str, Any]]:
    """An article with its text, as {id, url, ..., paragraphs: [[sentence, ...], ...]}"""
    r = rows(
        """select a.*, r.domain, r.description from articles a
        join roots r on r.id=a.root_id
        where a.id = cast(:i as uuid) and r.visible""",
        i=aid,
    )
    if not r or not r[0].tokens:
        return None
    a = r[0]
    trees: Dict[int, Any] = {}
    if a.tree:
        tree = Tree(url=a.url, authority=1.0)
        tree.load(a.tree)
        trees = dict(tree.simple_trees())
    # Sentence numbers in the stored tree count from 1, over all stored
    # sentences, so empty ones must be counted although they are left out
    paragraphs, num = [], 0
    for pg in json.loads(a.tokens):
        sents = []
        for sent in pg:
            num += 1
            if sent:
                t = simple_tree(trees[num], len(sent)) if num in trees else None
                sents.append(sentence(sent, t))
        if sents:
            paragraphs.append(sents)
    return dict(
        id=str(a.id),
        url=a.url,
        heading=clean(a.heading),
        author=clean(a.author),
        published=iso(a.timestamp),
        source=dict(domain=a.domain, name=a.description or a.domain),
        paragraphs=paragraphs,
    )


def article(aid: str) -> Optional[Dict[str, Any]]:
    """An article together with what is known about it"""
    doc = article_document(aid)
    if doc is None:
        return None
    names = rows(
        """select stem, cat, cnt from words where article_id = cast(:i as uuid)
        and (cat = 'entity' or cat like 'person%') order by cnt desc, stem""",
        i=aid,
    )
    places = {
        p.name
        for p in rows("select distinct name from locations where article_url = :u", u=doc["url"])
    }
    topics = rows(
        """select t.identifier, t.name from topics t join atopics x on x.topic_id=t.id
        where x.article_id = cast(:i as uuid)""",
        i=aid,
    )
    summaries = rows(
        "select language, summary from summaries where article_id = cast(:i as uuid)", i=aid
    )
    return dict(
        doc,
        topics=[dict(id=t.identifier, label=t.name) for t in topics],
        people=[r.stem for r in names if r.cat != "entity" and " " in r.stem],
        places=sorted(places),
        entities=[r.stem for r in names if r.cat == "entity" and r.stem not in places],
        summaries={
            SUMMARY_LANGUAGES[s.language]: clean(s.summary)
            for s in summaries
            if s.language in SUMMARY_LANGUAGES and s.summary
        },
        similar=similar(aid),
    )


@cached(1800)
def similar(aid: str) -> List[Dict[str, Any]]:
    res = rows(
        """select b.*, r.domain, r.description from articles a,
        lateral (select id, heading, timestamp, author, num_sentences, root_id,
            topic_embedding <=> a.topic_embedding as dist
            from articles order by topic_embedding <=> a.topic_embedding limit 25) b
        join roots r on r.id=b.root_id
        where a.id = cast(:i as uuid) and r.visible and b.heading > ''
        and b.dist > 0.0001 order by b.dist""",
        i=aid,
    )
    seen, out = set(), []
    for i in make_items(res):
        if i["heading"] not in seen:
            seen.add(i["heading"])
            out.append(i)
    return out[:6]


def leaves(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    if "p" in node:
        return [lf for child in node["p"] for lf in leaves(child)]
    return [node]


def parsed_token(leaf: Dict[str, Any]) -> Dict[str, Any]:
    """The parser's leaves are spelled out more than the tokens in the database
    are. Bring them into the same form."""
    t = dict(leaf, k=KIND_NUM.get(leaf.get("k", "WORD"), 6))
    if leaf.get("c"):
        t["m"] = [leaf.get("s"), leaf["c"], leaf.get("f"), leaf.get("b")]
    if t["k"] == KIND_NUM["PERSON"]:
        t["v"] = leaf.get("s") or leaf["x"]
    return t


def analyse(txt: str) -> Dict[str, Any]:
    """Parse text that the user typed in"""
    with PARSE_LOCK, SessionContext(read_only=True) as session:
        pgs, _, _ = TreeUtility.parse_text(session, txt)
    paragraphs = []
    for pg in pgs or []:
        sents = []
        for sent in pg:
            if isinstance(sent, dict):
                tree = build_tree(sent, lambda nd: nd.get("p"), lambda nd: nd.get("i"), [0])
                sents.append(sentence([parsed_token(lf) for lf in leaves(sent)], tree))
            elif sent:
                sents.append(sentence(sent, None))
        if sents:
            paragraphs.append(sents)
    return dict(paragraphs=paragraphs)
