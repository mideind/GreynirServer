"""Answers to questions, from the query modules that also answer the current site and
the apps, or failing that from GPT"""

from __future__ import annotations

from typing import Any, Deque, Dict, List, Optional

import re
import threading
import time
from collections import defaultdict, deque
from functools import partial

import images
import queries

from db import SessionContext

from .common import cached, clean, rows
from .documents import analyse
from .feed import FEED_COLS, feed, make_items
from .subjects import photo_of

MAX_QUESTION_CHARS = 256
MAX_ALTERNATIVES = 5
MAX_ARTICLES = 5
MAX_HEADLINES = 8

# Some query modules look for photos. As in subjects.photo_of(), they may only use
# those already found: a new search costs money and writes to the database. The
# modules import this function when the first question is asked, so replacing it
# here reaches them too.
images.get_image_url = partial(images.get_image_url, cache_only=True)  # type: ignore
queries.get_image_url = images.get_image_url  # type: ignore

# Types of answers that are based on what Greynir has read in the news
NEWS_TYPES = {"Person": "person", "Title": "person", "Entity": "entity"}

# These don't answer the question: they list articles or words that are vaguely related
UNWANTED_TYPES = {"Search", "Word"}

# The modules keep state while parsing
QUERY_LOCK = threading.Lock()


class TooManyQuestions(Exception):
    pass


class NoAnswer(Exception):
    pass


class Quota:
    """Limits the number of questions in a day, from each visitor and in all, since
    GPT costs money. Counted in memory, which suffices for a single process."""

    DAY = 24 * 60 * 60

    def __init__(self, per_visitor: int, total: int) -> None:
        self._per_visitor = per_visitor
        self._total = total
        self._times: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def spend(self, visitor: str) -> None:
        now = time.time()
        with self._lock:
            for who in list(self._times):
                times = self._times[who]
                while times and times[0] < now - self.DAY:
                    times.popleft()
                if not times:
                    del self._times[who]
            if (
                len(self._times.get(visitor, ())) >= self._per_visitor
                or sum(map(len, self._times.values())) >= self._total
            ):
                raise TooManyQuestions
            self._times[visitor].append(now)


QUOTA = Quota(per_visitor=50, total=500)


class GptQuery(queries.QueryOfLastResort):
    """A question for GPT. The module queries/gpt.py only serves queries that are
    logged, since it counts them in the log to limit their number. We don't log, so
    the limit is in Quota instead, and the module is told not to count."""

    def count_queries_of_type(self, qtype: str) -> int:
        return 0


def execute(query_class: Any, question: str, **kw: Any) -> Dict[str, Any]:
    """Run a query without going through queries.process_query(), which logs failed
    queries to the database even when they are marked as private"""
    with SessionContext(read_only=True) as session:
        return query_class(
            session,
            question,
            voice=False,
            # People often leave out capitals when they type
            auto_uppercase=question.islower(),
            location=None,
            client_id=None,
            client_type="www",
            client_version=None,
            **kw,
        ).execute()


def is_answered(result: Dict[str, Any]) -> bool:
    return bool(
        result.get("valid")
        and "error" not in result
        and result.get("answer")
        and result.get("qtype") not in UNWANTED_TYPES
    )


def article_links(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ids = list(dict.fromkeys(s["uuid"] for s in sources))[:MAX_ARTICLES]
    return make_items(
        rows(
            "select "
            + FEED_COLS
            + """ from articles a join roots r on r.id=a.root_id
            where a.id = any(cast(:i as uuid[])) and r.visible and a.heading > ''
            order by a.timestamp desc""",
            i=ids,
        )
    )


def news_answer(result: Dict[str, Any]) -> Dict[str, Any]:
    """An answer with the articles behind it, and other possible answers"""
    qtype, response = result["qtype"], result["response"]
    # Titles come as a list of people. People and entities have a list of what is
    # said about them, and also a list of all articles that mention them.
    answers = response if isinstance(response, list) else response["answers"]
    if not answers:
        raise NoAnswer
    first, others = answers[0], answers[1:]
    if qtype == "Title":
        # Single words are more often parsing slips than people
        others = [a for a in others if " " in a["answer"]]
    name = first["answer"] if qtype == "Title" else result["key"]
    kind = NEWS_TYPES[qtype]
    return dict(
        origin="news",
        source=None,
        text=first["answer"],
        name=dict(kind=kind, name=name),
        photo=photo_of(name) if kind == "person" else None,
        alternatives=[
            dict(
                text=a["answer"],
                name=dict(kind=kind, name=a["answer"]) if qtype == "Title" else None,
            )
            for a in others[:MAX_ALTERNATIVES]
        ],
        articles=article_links(first["sources"]),
        paragraphs=[],
    )


def count_outlets(item: Dict[str, Any]) -> int:
    """An outlet may have several versions of the same story, which don't count"""
    return len({i["source"]["domain"] for i in [item, *item["also"]]})


def headlines_answer(question: str) -> Dict[str, Any]:
    """The news module reads the headlines of RÚV. We know those of all outlets, and
    which stories have been covered by many of them."""
    source = "ruv.is" if re.search(r"rúv|ríkisútvarp", question.lower()) else ""
    items = feed("", source, "", "")["items"]
    # Sorting is stable, so the newest are first among equals
    items = sorted(items, key=count_outlets, reverse=True)[:MAX_HEADLINES]
    if not items:
        raise NoAnswer
    return dict(
        origin="headlines",
        source=None,
        text="Þetta er helst í fréttum" + (" á vef RÚV" if source else ""),
        name=None,
        photo=None,
        alternatives=[],
        articles=items,
        paragraphs=[],
    )


def with_unit(text: str, currency: str) -> str:
    """The currency module answers with a bare number, or a message if it has none"""
    if not text[:1].isdigit():
        return text
    return text + (" kr." if currency == "ISK" else " " + currency)


def text_answer(result: Dict[str, Any], origin: str) -> Dict[str, Any]:
    text = clean(result["answer"])
    if result.get("qtype") == "Currency":
        text = with_unit(text, result["key"])
    return dict(
        origin=origin,
        source=result.get("source") if origin == "greynir" else None,
        text=text,
        name=None,
        photo=None,
        alternatives=[],
        articles=[],
        # The client finds the names in it
        paragraphs=analyse(text)["paragraphs"],
    )


@cached(600)
def find_answer(question: str) -> Dict[str, Any]:
    """Raises NoAnswer if there is none, so that failures are not cached"""
    with QUERY_LOCK:
        result = execute(queries.Query, question, private=True)
    if is_answered(result):
        if result.get("qtype") in NEWS_TYPES:
            answer = news_answer(result)
        elif result.get("qtype") == "News":
            answer = headlines_answer(question)
        else:
            answer = text_answer(result, "greynir")
    else:
        result = execute(GptQuery, question, authenticated=True)
        if not is_answered(result):
            raise NoAnswer
        answer = text_answer(result, "gpt")
    return dict(question=result["q"], answer=answer)


def ask(question: str, visitor: str) -> Dict[str, Any]:
    QUOTA.spend(visitor)
    try:
        return find_answer(question)
    except NoAnswer:
        return dict(question=question, answer=None)
