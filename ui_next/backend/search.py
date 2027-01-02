"""Search for people, places, words and headings"""

from __future__ import annotations

from typing import Any, Dict, List

import re

from .common import BIN, TOWNS, clean, rows
from .inflection import CATEGORY_NAMES, is_indexed

Target = Dict[str, Any]


def hit(label: str, detail: str, target: Target) -> Dict[str, Any]:
    """A search result. The target says what it is; the client knows where that lives."""
    return dict(label=label, detail=detail or "", target=target)


def name_target(kind: str, name: str) -> Target:
    return dict(type="name", kind=kind, name=name)


def search(query: str) -> List[Dict[str, Any]]:
    """Search results in groups: [{label, hits}]"""
    q = clean(query).rstrip("?")
    # The old question form still works: "Hver er forseti Íslands?"
    q = re.sub(r"^(hver|hvað|hvar)\s+(er|eru)\s+", "", q, flags=re.I).strip()
    if len(q) < 2:
        return []
    groups: List[Dict[str, Any]] = []
    like = re.sub(r"([%_\\])", r"\\\1", q[0].upper() + q[1:]) + "%"
    holders = rows(
        """select p.name, count(*) as n from persons p join articles a on a.url=p.article_url
        where p.title_lc=:t and p.name like '% %'
        and a.timestamp > now() at time zone 'utc' - interval '1 year'
        group by 1 order by 2 desc limit 3""",
        t=q.lower(),
    )
    if holders:
        groups.append(
            dict(
                label="{0} er samkvæmt fréttum síðasta árs".format(q[0].upper() + q[1:]),
                hits=[
                    hit(h.name, "{0:,} sinnum".format(h.n).replace(",", "."), name_target("person", h.name))
                    for h in holders
                ],
            )
        )
    people = rows(
        """select name, count(*) as n from persons where name like :q and name like '% %'
        group by 1 order by 2 desc limit 6""",
        q=like,
    )
    if people:
        groups.append(
            dict(
                label="Fólk",
                hits=[hit(p.name, "", name_target("person", p.name)) for p in people],
            )
        )
    places = rows(
        """select name, count(*) as n from locations where name = :a
        and kind <> 'street' group by 1 limit 1""",
        a=q[0].upper() + q[1:],
    )
    if not places and q[0].upper() + q[1:] in TOWNS:
        places = [(q[0].upper() + q[1:],)]
    if places:
        groups.append(
            dict(
                label="Staðir",
                hits=[hit(p[0], "", name_target("place", p[0])) for p in places],
            )
        )
    # Any inflected form finds its dictionary entry
    words = []
    for w in dict.fromkeys((q, q.lower())) if " " not in q else ():
        _, ms = BIN.lookup(w)
        for m in ms:
            key = (m.ord, m.ofl)
            if (
                m.ofl in CATEGORY_NAMES
                and is_indexed(*key)
                and m.hluti not in ("ism", "föð", "móð")
                and key not in words
            ):
                words.append(key)
    if words:
        groups.append(
            dict(
                label="Orð",
                hits=[
                    hit(
                        o.replace("-", ""),
                        CATEGORY_NAMES[c],
                        dict(type="word", category=c, lemma=o),
                    )
                    for o, c in words[:5]
                ],
            )
        )
    heads = rows(
        """select a.id, a.heading, a.timestamp, r.description from articles a
        join roots r on r.id=a.root_id where r.visible and a.tree is not null
        and a.timestamp > now() at time zone 'utc' - interval '30 days'
        and a.timestamp <= now() at time zone 'utc'
        and replace(a.heading, chr(173), '') ilike :q order by a.timestamp desc limit 5""",
        q="%" + re.sub(r"([%_\\])", r"\\\1", q) + "%",
    )
    if heads:
        groups.append(
            dict(
                label="Fyrirsagnir síðustu 30 daga",
                hits=list(
                    {
                        clean(h.heading): hit(
                            clean(h.heading), h.description, dict(type="article", id=str(h.id))
                        )
                        for h in heads
                    }.values()
                ),
            )
        )
    return groups
