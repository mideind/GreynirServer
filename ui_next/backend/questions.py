"""Answers to questions, from the query modules that also answer the current site and
the apps, or failing that from GPT if it is switched on"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import os
import re
import sqlite3
import threading
import time
from contextlib import closing
from functools import partial

import images
import queries

from db import SessionContext

from . import STATE_DIR
from .common import cached, clean, rows
from .documents import analyse
from .feed import FEED_COLS, feed, make_items
from .subjects import photo_of

# GPT costs money and anyone can ask, so it must be switched on deliberately
USE_GPT = os.environ.get("UI_NEXT_GPT") == "1"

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
    """Limits the number of questions that go to GPT in a day, from each visitor and in
    all, since each one costs money. Kept in a small SQLite file, as all the processes
    of the server must share it and our connections to PostgreSQL are read-only."""

    DAY = 24 * 60 * 60

    def __init__(self, path: str, per_visitor: int, total: int) -> None:
        self._path = path
        self._per_visitor = per_visitor
        self._total = total

    def spend(self, visitor: str) -> None:
        now = time.time()
        with closing(sqlite3.connect(self._path, isolation_level=None)) as db:
            db.execute("create table if not exists spent (visitor text, time real)")
            # Leaving this block commits, or rolls back after an exception
            with db:
                # Lock before counting, so that no one else can spend in between
                db.execute("begin immediate")
                db.execute("delete from spent where time < ?", (now - self.DAY,))
                total, own = db.execute(
                    "select count(*), count(*) filter (where visitor = ?) from spent",
                    (visitor,),
                ).fetchone()
                if own >= self._per_visitor or total >= self._total:
                    raise TooManyQuestions
                db.execute("insert into spent values (?, ?)", (visitor, now))


QUOTA = Quota(os.path.join(STATE_DIR, "quota.sqlite"), per_visitor=50, total=500)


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


def headlines_answer(question: str) -> Dict[str, Any]:
    """The news module reads the headlines of RÚV. We know those of all outlets, and
    which stories have been covered by many of them."""
    source = "ruv.is" if re.search(r"rúv|ríkisútvarp", question.lower()) else ""
    items = feed("", source, "", "")["items"]
    # Sorting is stable, so the newest are first among equals
    items = sorted(items, key=lambda i: len(i["also"]), reverse=True)[:MAX_HEADLINES]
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
def own_answer(question: str) -> Dict[str, Any]:
    """Raises NoAnswer if there is none, so that failures are not cached"""
    with QUERY_LOCK:
        result = execute(queries.Query, question, private=True)
    if not is_answered(result):
        raise NoAnswer
    if result.get("qtype") in NEWS_TYPES:
        answer = news_answer(result)
    elif result.get("qtype") == "News":
        answer = headlines_answer(question)
    else:
        answer = text_answer(result, "greynir")
    return dict(question=result["q"], answer=answer)


@cached(600)
def gpt_answer(question: str) -> Dict[str, Any]:
    result = execute(GptQuery, question, authenticated=True)
    if not is_answered(result):
        raise NoAnswer
    return dict(question=result["q"], answer=text_answer(result, "gpt"))


def ask(question: str, visitor: str) -> Dict[str, Any]:
    try:
        return own_answer(question)
    except NoAnswer:
        pass
    if USE_GPT:
        QUOTA.spend(visitor)
        try:
            return gpt_answer(question)
        except NoAnswer:
            pass
    return dict(question=question, answer=None)
