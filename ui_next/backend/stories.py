"""Finding articles that tell the same story, so that the feed can fold them"""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

import json
import math
import re
from datetime import datetime

from .common import cached, rows

# Article vectors: the weight of each (stem, category), scaled to unit length
Vector = Dict[Tuple[str, str], float]

# Coverage of the same event comes within hours. Beyond that, weather reports
# and the monthly releases of Statistics Iceland look like the same story.
MAX_HOURS = 12
MAX_HOURS_COPY = 7 * 24

# The word overlap that a pair needs when it has neither, one or both of two kinds
# of support: shared names and similar headings. Support only counts if the topics
# are also similar. Topics are never enough by themselves: recipes, book reviews and
# weather reports from different days reach a similarity of 0.98.
MIN_OVERLAP = (0.5, 0.4, 0.2)
MIN_TOPIC = 0.8

# The share of the shorter text that is also found, word for word, in the longer one.
# The lower limit is for new versions of an article, which must also have very similar
# words, since some outlets end all their articles with the same long passages.
COPY = 0.8
NEW_VERSION = 0.5
VERSION_OVERLAP = 0.75


@cached(3600)
def common_words() -> Tuple[int, Dict[Tuple[str, str], int]]:
    """The number of recent articles, and how many of them each word occurs in"""
    recent = "a.timestamp > now() at time zone 'utc' - interval '3 days'"
    n = rows("select count(*) from articles a where " + recent)[0][0]
    counts = rows(
        """select w.stem, w.cat, count(*) from words w
        join articles a on a.id=w.article_id where """
        + recent
        + " group by 1,2 having count(*) > 1"
    )
    return max(n, 2), {(stem, cat): cnt for stem, cat, cnt in counts}


def word_vectors(ids: List[str]) -> Dict[str, Vector]:
    """The words of each article, where rare words weigh more than common ones"""
    total, counts = common_words()
    vectors: Dict[str, Vector] = {i: {} for i in ids}
    # One row for each article, as there are thousands of words on a page
    for aid, stems, cats, cnts in rows(
        """select article_id, array_agg(stem), array_agg(cat), array_agg(cnt)
        from words where article_id = any(cast(:i as uuid[])) group by 1""",
        i=ids,
    ):
        vec = {
            word: (1 + math.log(max(cnt, 1)))
            * math.log(total / min(counts.get(word, 1), total))
            for word, cnt in zip(zip(stems, cats), cnts)
        }
        length = math.sqrt(sum(w * w for w in vec.values())) or 1.0
        vectors[str(aid)] = {word: w / length for word, w in vec.items()}
    return vectors


def word_overlap(a: Vector, b: Vector) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(w * b[word] for word, w in a.items() if word in b)


def heading_words(heading: str) -> Set[str]:
    """The beginnings of the long words and names in a heading. Cutting
    them short is a simple way to disregard most inflectional endings."""
    return {
        w[:5].lower()
        for w in re.findall(r"\w+", heading)
        if len(w) >= 6 or (len(w) >= 4 and w[0].isupper())
    }


def heading_key(heading: str) -> Tuple[str, ...]:
    """Equal for headings that only differ in endings and punctuation"""
    return tuple(w[:4].lower() for w in re.findall(r"\w+", heading))


def text_runs(ids: List[str]) -> Dict[str, Set[Tuple[str, ...]]]:
    """All runs of five words in each article"""
    runs: Dict[str, Set[Tuple[str, ...]]] = {}
    for aid, toks in rows(
        "select id, tokens from articles where id = any(cast(:i as uuid[]))", i=ids
    ):
        text = " ".join(
            t.get("x", "") for pg in json.loads(toks or "[]") for sent in pg for t in sent
        )
        words = re.findall(r"\w+", text.replace("\xad", "").lower())
        runs[str(aid)] = set(zip(*(words[n:] for n in range(5))))
    return runs


def same_story(items: List[Dict[str, Any]]) -> Tuple[Set[Any], Set[Any]]:
    """The pairs of items that tell the same story, and those among them that
    are copies. A pair is given by its positions in the list, lower one first."""
    ids = [i["id"] for i in items]
    pos = {aid: n for n, aid in enumerate(ids)}
    vectors = word_vectors(ids)
    times = [datetime.fromisoformat(i["published"].rstrip("Z")) for i in items]
    names = [{(n["kind"], n["name"]) for n in i["names"]} for i in items]
    headings = [heading_words(i["heading"]) for i in items]
    keys = [heading_key(i["heading"]) for i in items]
    # Written so that it is also false for the undefined similarity of empty vectors
    similar = {
        (pos[str(a)], pos[str(b)])
        for a, b in rows(
            """select a.id, b.id from articles a, articles b
            where a.id = any(cast(:i as uuid[])) and b.id = any(cast(:i as uuid[]))
            and a.id <> b.id
            and a.topic_embedding <=> b.topic_embedding < :d""",
            i=ids,
            d=1 - MIN_TOPIC,
        )
    }
    weather = {
        pos[str(r[0])]
        for r in rows(
            """select x.article_id from atopics x join topics t on t.id=x.topic_id
            where t.identifier='weather' and x.article_id = any(cast(:i as uuid[]))""",
            i=ids,
        )
    }
    stories: Set[Tuple[int, int]] = set()
    maybe_copies: List[Tuple[int, int, float, float]] = []
    for x, a in enumerate(items):
        for y in range(x + 1, len(items)):
            hours = abs((times[x] - times[y]).total_seconds()) / 3600
            if hours > MAX_HOURS_COPY:
                continue
            va, vb = vectors[ids[x]], vectors[ids[y]]
            overlap = word_overlap(va, vb)
            # An outlet tells a story in several articles because they say different
            # things, and all weather reports use the same words. Such pairs are only
            # folded if the texts themselves are nearly the same.
            is_same_outlet = a["source"]["domain"] == items[y]["source"]["domain"]
            strict = is_same_outlet or (x in weather and y in weather)
            # Texts in other languages have no words that Greynir knows
            if (strict and overlap >= MIN_OVERLAP[0]) or not (va or vb):
                maybe_copies.append((x, y, overlap, hours))
            if hours > MAX_HOURS:
                continue
            # This is mostly for closed roads, which also count as weather
            if not is_same_outlet and len(keys[x]) > 1 and keys[x] == keys[y]:
                stories.add((x, y))
            if strict:
                continue
            support = 0
            if (x, y) in similar:
                support += len(names[x] & names[y]) >= 2
                support += len(headings[x] & headings[y]) >= 2
            if overlap >= MIN_OVERLAP[support]:
                stories.add((x, y))
    # Comparing the texts themselves is slower, so we only do it where it matters
    copies: Set[Tuple[int, int]] = set()
    if maybe_copies:
        runs = text_runs(sorted({ids[n] for pair in maybe_copies for n in pair[:2]}))
        for x, y, overlap, hours in maybe_copies:
            ra, rb = runs[ids[x]], runs[ids[y]]
            shared = len(ra & rb) / max(min(len(ra), len(rb)), 1)
            new_version = overlap >= VERSION_OVERLAP and hours <= MAX_HOURS
            if shared >= (NEW_VERSION if new_version else COPY):
                copies.add((x, y))
    return stories | copies, copies


def cluster(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Fold articles that tell the same story into the newest one of them"""
    if len(items) < 2:
        return items
    stories, copies = same_story(items)

    def match(group: List[int], y: int) -> float:
        """The share of a group that tells the same story as an article"""
        pairs = [(min(x, y), max(x, y)) for x in group]
        if any(pair in copies for pair in pairs):
            return 1.0
        return sum(pair in stories for pair in pairs) / len(group)

    def join(groups: List[List[int]], y: int) -> bool:
        """Add an article to the group that it matches best, if there is any. It must
        match at least half of it. Otherwise, a chain of articles could connect two
        stories that have little in common."""
        best = max(groups, key=lambda group: match(group, y), default=None)
        if best is None or match(best, y) < 0.5:
            return False
        best.append(y)
        return True

    groups: List[List[int]] = []
    for y in range(len(items)):
        if not join(groups, y):
            groups.append([y])
    # An article may have been left alone because those that it matches came later,
    # and joined another group
    for group in [g for g in groups if len(g) == 1]:
        others = [g for g in groups if g is not group and len(g) > 1]
        if join(others, group[0]):
            groups.remove(group)
    folded = [sorted(group) for group in groups]
    for first, *others in folded:
        items[first]["also"] = [items[y] for y in others]
    return [items[first] for first, *_ in sorted(folded)]
