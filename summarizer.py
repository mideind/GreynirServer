#!/usr/bin/env python3
"""

    Greynir: Natural language processing for Icelandic

    Article summarizer module

    Copyright (C) 2027 Miðeind ehf.

       This program is free software: you can redistribute it and/or modify
       it under the terms of the GNU General Public License as published by
       the Free Software Foundation, either version 3 of the License, or
       (at your option) any later version.
       This program is distributed in the hope that it will be useful,
       but WITHOUT ANY WARRANTY; without even the implied warranty of
       MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
       GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see http://www.gnu.org/licenses/.


    This module writes summaries of new articles, in Icelandic, English and
    Polish, with a GPT model. It runs regularly after the scraper, from
    scripts/runsummarizer.sh.

    Before this, a summary was only written when somebody opened the article's
    page (/summary.api), so that about 2% of articles had one and the first
    reader had to wait for it. The new site (ui_next) can't do that, since its
    connections to the database are read-only.

    The cost is bounded in three ways, as every summary is paid for:

      * only recent articles that visitors can see, and that have enough text
        to be worth summarizing, are included;
      * no more than a given number of articles is summarized in 24 hours,
        counting those that /summary.api takes care of;
      * a run stops when the API fails repeatedly.

    OPENAI_API_KEY must be in the environment or in .env. The model is set
    with OPENAI_SUMMARY_MODEL (see queries/util/openai_gpt.py).

"""

from typing import Dict, List, NamedTuple, Optional, Tuple

import getopt
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

# The OpenAI module reads its settings when it is imported
load_dotenv()

import openai  # noqa: E402

from reynir.basics import ConfigError  # noqa: E402

from settings import Settings  # noqa: E402
from article import Article as ArticleProxy  # noqa: E402
from db import IntegrityError, Session, SessionContext, dbfunc, desc  # noqa: E402
from db.models import Article, Root, Summary  # noqa: E402
from queries.util.openai_gpt import (  # noqa: E402
    OPENAI_KEY_PRESENT,
    SUMMARY_MODEL,
    summarize,
)

# The languages to summarize in, as in routes/api.py
LANGUAGES = ("is_IS", "en_US", "pl_PL")

# The language whose summary also holds the text that was summarized
TEXT_LANGUAGE = "is_IS"

# Articles shorter than this are hardly longer than their summary
MIN_SENTENCES = 5

# Articles older than this are left alone. Most are only hours old when they
# are scraped; the rest of the window is there to catch up after an outage.
DEFAULT_DAYS = 2

# The most articles to summarize in one run
DEFAULT_LIMIT = 250

# The most articles to summarize in 24 hours. About 350 are published per day.
DEFAULT_DAILY_LIMIT = 1000

# Number of simultaneous API calls. A call takes 3-4 seconds.
WORKERS = 4


class Job(NamedTuple):
    """An article to summarize, and the languages it lacks a summary in"""

    article_id: str
    heading: str
    languages: List[str]


def _now() -> datetime:
    """Return the current time in UTC"""
    return datetime.now(timezone.utc)


def _timestamp() -> str:
    """The time in the format that the other pipeline programs log"""
    return "{0}".format(_now())[0:19]


def remaining_today(session: Session, daily_limit: int) -> int:
    """How many more articles may be summarized, given the last 24 hours"""
    done: Optional[int] = (
        session.query(dbfunc.count(Summary.article_id.distinct()))
        .filter(Summary.timestamp > _now() - timedelta(days=1))
        .scalar()
    )
    return max(0, daily_limit - (done or 0))


def jobs_to_do(session: Session, days: int, limit: int) -> List[Job]:
    """Find articles that lack summaries, the newest first"""
    now = _now()
    articles = (
        session.query(Article.id, Article.heading)
        .join(Root, Article.root_id == Root.id)
        .filter(Root.visible)
        .filter(Article.timestamp > now - timedelta(days=days))
        .filter(Article.timestamp <= now)
        .filter(Article.tokens != None)
        .filter(Article.heading > "")
        .filter(Article.num_sentences >= MIN_SENTENCES)
        .order_by(desc(Article.timestamp))
        .all()
    )
    have: Dict[str, List[str]] = {}
    ids = [str(article_id) for article_id, _ in articles]
    if ids:
        for article_id, language in session.query(
            Summary.article_id, Summary.language
        ).filter(Summary.article_id.in_(ids)):
            have.setdefault(str(article_id), []).append(language)
    jobs: List[Job] = []
    for article_id, heading in articles:
        if len(jobs) >= limit:
            break
        present = have.get(str(article_id), [])
        missing = [lang for lang in LANGUAGES if lang not in present]
        if missing:
            jobs.append(Job(str(article_id), heading, missing))
    return jobs


def article_text(article_id: str) -> str:
    """Return the text of an article, or an empty string if it is gone"""
    with SessionContext(read_only=True) as session:
        a = ArticleProxy.load_from_uuid(article_id, session)
        return "" if a is None else a.text().strip()


def write_summaries(text: str, languages: List[str]) -> Optional[Dict[str, str]]:
    """Have the model summarize a text. Returns None if the API failed."""
    try:
        return summarize(text, languages)
    except openai.OpenAIError as e:
        print("!!! {0}: {1}".format(type(e).__name__, e))
        return None


def store(job: Job, text: str, summaries: Dict[str, str]) -> bool:
    """Store the summaries of an article, in a transaction of their own"""
    now = _now()
    try:
        with SessionContext(commit=True) as session:
            for language, summary in summaries.items():
                session.add(
                    Summary(
                        article_id=job.article_id,
                        language=language,
                        summary=summary,
                        text=text if language == TEXT_LANGUAGE else "",
                        timestamp=now,
                    )
                )
        return True
    except IntegrityError:
        # While the model was writing, the article was scraped again, which
        # gives it a new id, or its page was opened and /summary.api was faster
        print("Article changed in the meantime: {0}".format(job.heading))
        return False


def run_jobs(jobs: List[Job], dry_run: bool = False) -> Tuple[int, bool]:
    """Summarize articles, a few at a time. Returns the number of articles
    that got summaries, and whether the API worked."""
    done = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for i in range(0, len(jobs), WORKERS):
            # Only the API calls are made in threads. No database session is
            # open in the meantime.
            batch = [
                (job, text)
                for job in jobs[i : i + WORKERS]
                if (text := article_text(job.article_id))
            ]
            results = list(
                pool.map(lambda b: write_summaries(b[1], b[0].languages), batch)
            )
            for (job, text), summaries in zip(batch, results):
                if not summaries:
                    print("No summary: {0}".format(job.heading))
                elif dry_run:
                    print("{0}\n   {1}".format(job.heading, summaries))
                    done += 1
                elif store(job, text, summaries):
                    done += 1
            if batch and all(r is None for r in results):
                # The client has already retried each of these calls. This is
                # an outage, an invalid key or an account that is out of funds.
                return done, False
    return done, True


def summarize_articles(
    limit: int, daily_limit: int, days: int, dry_run: bool = False
) -> int:
    """Summarize the articles that need it. Returns a process exit code."""
    print("------ Greynir starting summarization -------")
    print("Model: {0}".format(SUMMARY_MODEL))
    print("Time: {0}".format(_timestamp()))

    if not OPENAI_KEY_PRESENT:
        print("Cannot summarize without OPENAI_API_KEY", file=sys.stderr)
        return 1

    t0 = time.time()
    with SessionContext(read_only=True) as session:
        remaining = remaining_today(session, daily_limit)
        if remaining < limit:
            print("Only {0} left of {1} per day".format(remaining, daily_limit))
        jobs = jobs_to_do(session, days, min(limit, remaining))

    done, ok = run_jobs(jobs, dry_run)

    print("\n------ Summarization completed -------")
    print("Articles summarized: {0} of {1}".format(done, len(jobs)))
    print("Total time: {0:.2f} seconds".format(time.time() - t0))
    print("Time: {0}\n".format(_timestamp()))
    if not ok:
        print("Stopped, as the OpenAI API is failing", file=sys.stderr)
        return 1
    return 0


USAGE = """

    Greynir - Natural language processing for Icelandic

    Article summarizer

    Usage:
        python summarizer.py [options]

    Options:
        -h, --help: Show this help text
        -l N, --limit=N: Summarize at most N articles (default {0})
        -m N, --daily-limit=N: Summarize at most N articles in 24 hours
            (default {1})
        -d N, --days=N: Only summarize articles from the last N days
            (default {2})
        -n, --dry-run: Print the summaries instead of storing them.
            The API is still called, and costs money.

""".format(DEFAULT_LIMIT, DEFAULT_DAILY_LIMIT, DEFAULT_DAYS)


def main(argv: Optional[List[str]] = None) -> int:
    """Guido van Rossum's pattern for a Python main function"""
    limit = DEFAULT_LIMIT
    daily_limit = DEFAULT_DAILY_LIMIT
    days = DEFAULT_DAYS
    dry_run = False
    try:
        opts, args = getopt.getopt(
            sys.argv[1:] if argv is None else argv,
            "hl:m:d:n",
            ["help", "limit=", "daily-limit=", "days=", "dry-run"],
        )
        if args:
            raise ValueError("No arguments expected")
        for o, a in opts:
            if o in ("-h", "--help"):
                print(USAGE)
                return 0
            if o in ("-l", "--limit"):
                limit = int(a)
            elif o in ("-m", "--daily-limit"):
                daily_limit = int(a)
            elif o in ("-d", "--days"):
                days = int(a)
            elif o in ("-n", "--dry-run"):
                dry_run = True
    except (getopt.error, ValueError) as e:
        print(e, file=sys.stderr)
        print("For help use --help", file=sys.stderr)
        return 2

    try:
        Settings.read("config/Greynir.conf")
    except ConfigError as e:
        print("Configuration error: {0}".format(e), file=sys.stderr)
        return 2

    return summarize_articles(limit, daily_limit, days, dry_run)


if __name__ == "__main__":
    sys.exit(main())
