"""The news feed: articles with excerpts and names, newest first"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import json
from datetime import datetime
from uuid import UUID

from .common import cached, clean, iso, rows
from .stories import cluster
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


def make_items(res: List[Any]) -> List[Dict[str, Any]]:
    """Turn article rows into feed items, still without excerpts and names"""
    return [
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


def add_excerpts(items: List[Dict[str, Any]]) -> None:
    byid = {i["id"]: i for i in items}
    for aid, toks in rows(
        "select id, tokens from articles where id = any(cast(:i as uuid[]))", i=list(byid)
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


def add_names(items: List[Dict[str, Any]]) -> None:
    byid = {i["id"]: i for i in items}
    for aid, stem, cat in rows(
        """select article_id, stem, cat from words
        where article_id = any(cast(:i as uuid[]))
        and (cat = 'entity' or (cat like 'person%%' and stem like '%% %%'))
        order by (cat = 'entity'), cnt desc, stem""".replace("%%", "%"),
        i=list(byid),
    ):
        kind = "entity" if cat == "entity" else "person"
        byid[str(aid)]["names"].append(dict(kind=kind, name=stem))


def keep_newest(item: Dict[str, Any]) -> None:
    """Show who else tells the story: only the newest article of each outlet. Outlets
    often publish an article again, with the same heading or a slightly changed one."""
    seen = {item["source"]["domain"]}
    newest = []
    # The newest articles come first
    for other in item["also"]:
        if other["source"]["domain"] not in seen:
            seen.add(other["source"]["domain"])
            newest.append(other)
    item["also"] = newest


def parse_cursor(cursor: str) -> Tuple[Optional[datetime], List[str]]:
    """A cursor is the time that a page ends at, followed by the older articles that
    have already been shown, since they were folded into newer ones"""
    if not cursor:
        return None, []
    time, *shown = cursor.split(",")
    return datetime.fromisoformat(time), [str(UUID(i)) for i in shown]


@cached(90)
def feed(topic: str, source: str, name: str, before: str) -> Dict[str, Any]:
    """The newest articles that match the filters, and a cursor to older ones"""
    start, shown = parse_cursor(before)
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
    if start:
        cond += " and a.timestamp < :start and a.id <> all(cast(:shown as uuid[]))"
        kw.update(start=start, shown=shown)
    # A story may go on beyond the end of the page. It is shown here in full, so we
    # have to look at the articles of the next page as well.
    res = rows(
        "select "
        + FEED_COLS
        + """ from articles a join roots r on r.id=a.root_id
        where r.visible and a.tree is not null and a.heading > ''
        and a.num_sentences > 0 and a.timestamp <= now() at time zone 'utc'"""
        + cond
        + " order by a.timestamp desc limit :n",
        n=2 * PAGE_SIZE,
        **kw,
    )
    end = res[PAGE_SIZE - 1].timestamp if len(res) > PAGE_SIZE else None
    # The next page begins below this time, so all articles that have it belong here
    on_page = {str(r.id) for r in res if end is None or r.timestamp >= end}
    items = make_items(res)
    add_names(items)
    items = [i for i in cluster(items) if i["id"] in on_page]
    add_excerpts(items)
    # Those that were passed to us need not be passed on: this page skipped them, and
    # so it ends below them
    folded = [f["id"] for i in items for f in i["also"] if f["id"] not in on_page]
    # This must come after the line above, or hidden articles would be on the next page
    for item in items:
        keep_newest(item)
    cursor = ",".join([end.isoformat(), *folded]) if end else None
    return dict(items=items, next=cursor)
