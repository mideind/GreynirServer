"""People, places, entities and words: who and what is in the news, and where"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from datetime import timedelta

from sqlalchemy.exc import OperationalError

from images import get_image_url

from .common import TOWNS, cached, clean, iso, rows, utcnow
from .feed import FEED_COLS, add_excerpts, add_names, make_items
from .inflection import CATEGORY_NAMES, inflection

NAME_KINDS = ("person", "place", "entity")


def town_location(name: str) -> Dict[str, float]:
    lat, lon = TOWNS[name]
    return dict(lat=lat, lon=lon)


@cached(600)
def top_people(days: int, limit: int) -> List[Dict[str, Any]]:
    res = rows(
        """select w.stem as name, count(*) as n from words w
        join articles a on a.id=w.article_id join roots r on r.id=a.root_id
        where r.visible and a.timestamp > now() at time zone 'utc' - make_interval(days => :d)
        and w.cat like 'person%' and w.stem like '% %'
        group by 1 order by 2 desc, 1 limit :l""",
        d=days,
        l=limit,
    )
    return [dict(name=r.name, count=r.n) for r in res]


@cached(600)
def top_places(days: int, limit: int) -> Dict[str, Any]:
    """Places in Iceland (for the map) and foreign countries (for the list)"""
    res = rows(
        """select l.name, l.kind, l.country, max(l.latitude) as lat,
        max(l.longitude) as lon, count(distinct l.article_url) as n
        from locations l join articles a on a.url=l.article_url
        join roots r on r.id=a.root_id
        where r.visible and a.timestamp > now() at time zone 'utc' - make_interval(days => :d)
        group by 1,2,3 order by 6 desc""",
        d=days,
    )
    towns = rows(
        # Materialized, and with the stem index out of reach: starting from the
        # stems would read every mention of Reykjavík since 2015
        """with recent as materialized (select a.id from articles a
            join roots r on r.id=a.root_id where r.visible and a.timestamp >
            now() at time zone 'utc' - make_interval(days => :d))
        select w.stem as name, count(*) as n from recent
        join words w on w.article_id=recent.id
        where w.cat in ('kk', 'kvk', 'hk') and w.stem || '' = any(:t) group by 1""",
        d=days,
        t=list(TOWNS),
    )
    iceland = [dict(name=t.name, count=t.n, **town_location(t.name)) for t in towns]
    abroad = []
    for r in res:
        if r.kind == "country" and r.country != "IS":
            abroad.append(dict(name=r.name, count=r.n))
        elif r.country == "IS" and r.kind == "placename" and r.lat:
            if r.name not in TOWNS:
                iceland.append(dict(name=r.name, count=r.n, lat=r.lat, lon=r.lon))
    iceland.sort(key=lambda p: -p["count"])
    return dict(iceland=iceland[:limit], abroad=abroad[:limit])


@cached(3600)
def top_words(limit: int) -> List[Dict[str, Any]]:
    """Nouns that are in unusually many articles this week, compared with the
    four weeks before. Plain counts would just give "maður", "ár" and "dagur"."""
    # 'offset 0' makes the planner look up the words of each article. Left to itself it
    # has read the entire words table instead, when it had misjudged the number of
    # articles there. See n_distinct for words.article_id, which is set by hand.
    res = rows(
        """with a as materialized (select a.id, a.timestamp >
                now() at time zone 'utc' - interval '7 days' as new
            from articles a join roots r on r.id=a.root_id where r.visible
            and a.timestamp > now() at time zone 'utc' - interval '35 days'
            and a.timestamp <= now() at time zone 'utc'),
        n as (select count(*) filter (where new) as new,
            count(*) filter (where not new) as old from a)
        select w.stem, w.cat, count(*) filter (where a.new) as n,
            count(*) filter (where not a.new) as before,
            (select new from n) as total, (select old from n) as total_before
        from a cross join lateral (select stem, cat from words
            where article_id=a.id and cat in ('kk', 'kvk', 'hk') offset 0) w
        group by 1, 2 having count(*) filter (where a.new) >= 12""",
    )
    out = []
    for r in res:
        # Capitalized nouns are names of places and institutions
        if r.stem[:1].isupper() or len(r.stem) < 3:
            continue
        # The constant keeps words that were almost absent before from winning on noise
        ratio = (r.n / max(r.total, 1)) / ((r.before + 4) / max(r.total_before, 1))
        if ratio > 1.5:
            out.append((ratio * r.n**0.5, r))
    out.sort(key=lambda x: -x[0])
    return [
        dict(lemma=r.stem.replace("-", ""), category=r.cat, count=r.n)
        for _, r in out[:limit]
    ]


@cached(3600)
def mentions(kind: str, name: str, cat: str) -> Dict[str, Any]:
    """Articles that mention a name or a word, over the past year, or over
    the past eight weeks for those so common that a year takes too long"""
    # The parser marks the joints of compounds that it has split by itself
    # ("tækni-vandræði"), but the words table has their stems without hyphens
    # (see TreeUtility._word_tuple). Names keep theirs, also in that table.
    stem = name.replace("-", "") if kind in ("word", "place") else name
    if kind == "place":
        src = """select a.id, a.timestamp from articles a where (a.url in
            (select article_url from locations where name=:name) or a.id in
            (select article_id from words where stem=:stem and cat in ('kk', 'kvk', 'hk')))"""
    else:
        src = """select a.id, a.timestamp from words w
            join articles a on a.id=w.article_id where w.stem=:stem"""
        src += {
            "person": " and w.cat like 'person%'",
            "entity": " and w.cat='entity'",
        }.get(kind, " and w.cat=:cat")
    kw: Dict[str, Any] = dict(stem=stem)
    if kind == "place":
        kw["name"] = name
    if kind == "word":
        kw["cat"] = cat
    nweeks = 52
    since = utcnow() - timedelta(weeks=nweeks)
    try:
        res = rows(
            src + " and a.timestamp > :since and a.timestamp <= now() at time zone 'utc'",
            since=since,
            timeout=4000,
            **kw,
        )
    except OperationalError:
        # Go through the recent articles instead of through all the mentions
        nweeks = 8
        since = utcnow() - timedelta(weeks=nweeks)
        if kind == "place":
            hit = """(exists (select 1 from locations l where l.article_url=a.url
                and l.name || '' = :name) or exists (select 1 from words w
                where w.article_id=a.id and w.stem=:stem and w.cat in ('kk', 'kvk', 'hk')))"""
        else:
            hit = "exists (select 1 from words w where w.article_id=a.id and w.stem=:stem"
            hit += {
                "person": " and w.cat like 'person%')",
                "entity": " and w.cat='entity')",
            }.get(kind, " and w.cat=:cat)")
        res = rows(
            """with recent as materialized (select id, url, timestamp from articles
                where timestamp > :since and timestamp <= now() at time zone 'utc')
            select a.id, a.timestamp from recent a where """
            + hit,
            since=since,
            **kw,
        )
    weeks = [0] * nweeks
    for r in res:
        weeks[min(nweeks - 1, (r.timestamp - since).days // 7)] += 1
    recent = [
        str(r.id) for r in sorted(res, key=lambda r: r.timestamp, reverse=True)[:300]
    ]
    items = make_items(
        rows(
            "select "
            + FEED_COLS
            + """ from articles a join roots r on r.id=a.root_id
            where a.id = any(cast(:i as uuid[])) and r.visible and a.heading > ''
            and a.tree is not null order by a.timestamp desc""",
            i=recent[:40],
        )
    )[:25]
    add_names(items)
    add_excerpts(items)
    co = rows(
        """select stem as name, count(*) as n from words
        where article_id = any(cast(:i as uuid[])) and cat like 'person%'
        and stem like '% %' and stem <> :name group by 1 having count(*) > 1
        order by 2 desc, 1 limit 12""",
        i=recent,
        name=name,
    )
    return dict(
        total=len(res),
        weeks=[
            dict(start=iso(since + timedelta(weeks=ix)), count=n)
            for ix, n in enumerate(weeks)
        ],
        articles=items,
        related=[dict(name=r.name, count=r.n) for r in co],
    )


@cached(900)
def titles_of(name: str) -> List[Dict[str, Any]]:
    """What people are called in the news, most common first, near-duplicates merged"""
    res = rows(
        """select p.title, count(*) as n, max(a.timestamp) as last from persons p
        join articles a on a.url=p.article_url where p.name=:n
        group by 1 order by 2 desc limit 60""",
        n=name,
    )
    out: Dict[str, List[Any]] = {}
    for r in res:
        t = clean(r.title)
        if not 3 < len(t) <= 70:
            continue
        e = out.setdefault(t.lower(), [t, 0, r.last])
        e[1] += r.n
        e[2] = max(e[2], r.last)
    # A title seen only once is more often a parsing slip than a fact
    top = [e for e in out.values() if e[1] > 1] or list(out.values())[:3]
    top.sort(key=lambda e: -e[1])
    return [dict(title=t, count=n, last=iso(last)) for t, n, last in top[:8]]


@cached(900)
def definitions_of(name: str) -> List[Dict[str, Any]]:
    """What the news say that an entity is"""
    res = rows(
        """select verb, definition, count(*) as n from entities
        where name=:n and length(definition) between 4 and 110
        group by 1,2 order by 3 desc, length(definition) limit 6""",
        n=name,
    )
    return [dict(verb=r.verb, definition=r.definition) for r in res]


def photo_of(name: str) -> Optional[Dict[str, Any]]:
    """A photo that the current site has already found by searching for the name.
    Photos that users have reported as wrong are skipped."""
    # cache_only: never search anew, which costs money and writes to the database
    img = get_image_url(name, thumb=True, cache_only=True)
    if img is None or not img.link.startswith(("https://", "http://")):
        return None
    return dict(
        url=img.src, width=img.width, height=img.height, page=img.link, site=img.origin
    )


def location_of(name: str) -> Optional[Dict[str, float]]:
    """The coordinates of a place, if it is in Iceland"""
    if name in TOWNS:
        return town_location(name)
    g = rows(
        """select latitude as lat, longitude as lon, country from locations
        where name=:n and latitude is not null limit 1""",
        n=name,
    )
    if g and g[0].country == "IS":
        return dict(lat=g[0].lat, lon=g[0].lon)
    return None


def name_subject(kind: str, name: str) -> Dict[str, Any]:
    return dict(
        kind=kind,
        name=name,
        mentions=mentions(kind, name, ""),
        photo=photo_of(name) if kind == "person" else None,
        titles=titles_of(name) if kind == "person" else [],
        definitions=definitions_of(name) if kind == "entity" else [],
        location=location_of(name) if kind == "place" else None,
    )


def name_brief(kind: str, name: str) -> Dict[str, Any]:
    """The little that fits in the reader's side panel"""
    facts: List[str] = []
    if kind == "person":
        facts = [t["title"] for t in titles_of(name)[:4]]
    elif kind == "entity":
        facts = [d["verb"] + " " + d["definition"] for d in definitions_of(name)[:3]]
    return dict(facts=facts, photo=photo_of(name) if kind == "person" else None)


def word_subject(category: str, lemma: str, bin_id: int) -> Dict[str, Any]:
    return dict(
        lemma=lemma.replace("-", ""),
        category=category,
        categoryName=CATEGORY_NAMES.get(category, category),
        mentions=mentions("word", lemma, category),
        inflection=inflection(lemma, category, bin_id=bin_id),
    )
