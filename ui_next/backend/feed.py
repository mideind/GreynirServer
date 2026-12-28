"""The news feed: articles with excerpts and names, newest first"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import json
from datetime import datetime

from .common import cached, clean, iso, rows
from .tokens import plain

PAGE_SIZE = 40

# The filter on the front page is an Icelandic sentence, so its blanks need
# the right case: topics in the accusative (um ...), sources in the dative (frá ...)
TOPIC_ACC = {
    "accidents": "slys og lögreglumál",
    "health": "heilsu og lífsstíl",
    "sport": "íþróttir",
    "culture": "menningu og listir",
    "business": "viðskipti",
    "weather": "veður",
    "politics": "stjórnmál",
    "economy": "efnahagsmál",
    "salmon": "veiði",
    "technology": "tækni og tölvur",
    "immigration": "innflytjendur",
}
SOURCE_DAT = {
    "mbl.is": "Morgunblaðinu",
    "visir.is": "Vísi",
    "ruv.is": "RÚV",
    "dv.is": "DV",
    "heimildin.is": "Heimildinni",
    "bb.is": "Bæjarins besta",
    "bbl.is": "Bændablaðinu",
    "vb.is": "Viðskiptablaðinu",
    "hagstofa.is": "Hagstofunni",
    "sedlabanki.is": "Seðlabankanum",
}


def source_dat(domain: str, descr: str) -> str:
    if domain in SOURCE_DAT:
        return SOURCE_DAT[domain]
    return descr + "nu" if descr.endswith("ráðuneyti") else descr


@cached(300)
def feed_filters() -> Dict[str, Any]:
    """Topics and sources that have had articles in the last two weeks"""
    topics = rows(
        """select t.identifier, t.name, count(*) from topics t
        join atopics x on x.topic_id=t.id join articles a on a.id=x.article_id
        where a.timestamp > now() at time zone 'utc' - interval '14 days'
        group by 1,2 order by 3 desc"""
    )
    sources = rows(
        """select r.domain, min(r.description), count(*) from roots r
        join articles a on a.root_id=r.id where r.visible
        and a.timestamp > now() at time zone 'utc' - interval '14 days'
        group by 1 order by 3 desc"""
    )
    return dict(
        topics=[dict(id=i, label=TOPIC_ACC.get(i, n.lower())) for i, n, _ in topics],
        sources=[dict(id=d, label=source_dat(d, s or d)) for d, s, _ in sources],
    )


FEED_COLS = """a.id, a.heading, a.timestamp, a.author, a.num_sentences,
    r.domain, r.description"""


def make_items(res: List[Any], excerpts: bool = True) -> List[Dict[str, Any]]:
    """Turn article rows into feed items, optionally with excerpts and names"""
    items = [
        dict(
            id=str(r.id),
            heading=clean(r.heading),
            published=iso(r.timestamp),
            source=dict(domain=r.domain, name=r.description or r.domain),
            excerpt="",
            names=[],
            also=[],
        )
        for r in res
    ]
    if not items or not excerpts:
        return items
    byid = {i["id"]: i for i in items}
    ids = list(byid)
    for aid, toks in rows(
        "select id, tokens from articles where id = any(cast(:i as uuid[]))", i=ids
    ):
        ex = ""
        for pg in json.loads(toks or "[]"):
            for sent in pg:
                ex += plain(sent) + " "
                if len(ex) > 170:
                    break
            if len(ex) > 170:
                break
        ex = ex.strip()
        if len(ex) > 210:
            ex = ex[:200].rsplit(" ", 1)[0].rstrip(",;:–-") + " …"
        byid[str(aid)]["excerpt"] = ex
    for aid, stem, cat in rows(
        """select article_id, stem, cat from words
        where article_id = any(cast(:i as uuid[]))
        and (cat = 'entity' or (cat like 'person%%' and stem like '%% %%'))
        order by (cat = 'entity'), cnt desc, stem""".replace("%%", "%"),
        i=ids,
    ):
        kind = "entity" if cat == "entity" else "person"
        byid[str(aid)]["names"].append(dict(kind=kind, name=stem))
    return items


def cluster(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Fold coverage of the same story by different outlets into one item.
    Topic similarity alone is too lenient (two football matches look alike),
    so we also require that the articles share at least two names."""
    if len(items) < 2:
        return items
    byid = {i["id"]: i for i in items}
    pairs = rows(
        """select a.id, b.id from articles a, articles b
        where a.id = any(cast(:i as uuid[])) and b.id = any(cast(:i as uuid[]))
        and a.timestamp > b.timestamp and a.root_id <> b.root_id
        and 1 - (a.topic_embedding <=> b.topic_embedding) > 0.8
        order by a.topic_embedding <=> b.topic_embedding""",
        i=list(byid),
    )
    names = {i["id"]: {(n["kind"], n["name"]) for n in i["names"]} for i in items}
    folded: Dict[str, str] = {}
    for x, y in pairs:
        p, c = byid[str(x)], byid[str(y)]
        if c["id"] in folded or p["id"] in folded or c["also"]:
            continue
        if len(names[p["id"]] & names[c["id"]]) >= 2:
            folded[c["id"]] = p["id"]
            p["also"].append(c)
    return [i for i in items if i["id"] not in folded]


@cached(90)
def feed(topic: str, source: str, name: str, before: str) -> Dict[str, Any]:
    """The newest articles that match the filters, and a cursor to older ones"""
    cond, kw = "", {}  # type: Tuple[str, Dict[str, Any]]
    if topic:
        cond += """ and exists (select 1 from atopics x join topics t on t.id=x.topic_id
            where x.article_id=a.id and t.identifier=:topic)"""
        kw["topic"] = topic
    if source:
        cond += " and r.domain=:source"
        kw["source"] = source
    if name:
        cond += """ and (a.id in (select article_id from words where stem=:name)
            or a.url in (select article_url from locations where name=:name))"""
        kw["name"] = name
    if before:
        cond += " and a.timestamp < :before"
        kw["before"] = datetime.fromisoformat(before)
    res = rows(
        "select "
        + FEED_COLS
        + """ from articles a join roots r on r.id=a.root_id
        where r.visible and a.tree is not null and a.heading > ''
        and a.num_sentences > 0 and a.timestamp <= now() at time zone 'utc'"""
        + cond
        + " order by a.timestamp desc limit :n",
        n=PAGE_SIZE,
        **kw,
    )
    items = make_items(res)
    nxt = res[-1].timestamp.isoformat() if len(res) == PAGE_SIZE else None
    return dict(items=cluster(items), next=nxt)
