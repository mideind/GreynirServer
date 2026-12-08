#!/usr/bin/env python
"""

    Greynir: Natural language processing for Icelandic

    Scraper module

    Copyright (C) 2026 Miðeind ehf.
    Original author: Vilhjálmur Þorsteinsson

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


    This module implements a simple web scraper and spider.

    The scraper works from a set of root URLs to periodically scrape child
    URLs from the same parent domain. The root URLs and the
    scraping output are stored in tables in a PostgreSQL database
    and accessed via SQLAlchemy.

"""

from types import ModuleType

from typing import Any, Iterable, List, Optional, Set, Union, cast

import sys
import os
import gc
import getopt
import time
import logging

import traceback
from datetime import datetime, timedelta, timezone

# Uncomment the following to force running in a single process,
# for instance for debugging
# from multiprocessing.dummy import Pool
# cpu_count = lambda: 1
from multiprocessing import Pool, cpu_count, get_context

# Pools below are created from an explicit "fork" context rather than the
# default one. Python 3.14 changed the default start method on Linux from
# "fork" to "forkserver", and a forkserver worker is a fresh interpreter that
# never runs main(): it therefore never calls Settings.read(), so every setting
# from config/Greynir.conf silently reverts to its default in the worker.
#
# This does not currently break scraping -- db_hostname and db_port are
# commented out in the conf, so the worker picks the same values out of the
# environment that the parent used -- but it means any setting the workers come
# to depend on would silently be wrong rather than absent, which is the kind of
# failure this codebase has been bitten by before. processor.py hit the fatal
# version of the same change: see the comment on its pool.
_FORK_CTX = get_context("fork")

from settings import Settings, ConfigError
from fetcher import Fetcher
from article import Article

from db import SessionContext, IntegrityError
from sqlalchemy import and_, exists, or_

from db.models import Root, Article as ArticleRow, ReparseRefusal, ScrapeFailure
from db.setup import init_roots

import feedparser  # type: ignore


# An article that could not be fetched is attempted this many times in all
SCRAPE_MAX_ATTEMPTS = 8
# The wait after the first failed attempt; it doubles after each failure.
# With the scraper running every 30 minutes, the eight attempts are thus
# made about 0, 0.5, 1.5, 3.5, 7, 14, 27.5 and 54.5 hours after the
# article was first seen. The wait is a little short of the scraping
# interval, so that an attempt is not put off by a whole run just because
# the previous one was made a few seconds into its run.
SCRAPE_RETRY_BASE = timedelta(minutes=25)


def scrape_retry_delay(attempts: int) -> Optional[timedelta]:
    """Return how long to wait before fetching an article again, given the
    number of attempts that have failed so far, or None if that was the
    last one"""
    if attempts >= SCRAPE_MAX_ATTEMPTS:
        return None
    return SCRAPE_RETRY_BASE * 2 ** (max(attempts, 1) - 1)


def roots_without_helper(session: Any) -> List[Root]:
    """Return the roots whose scrape helper cannot be loaded, for instance
    because the module or class named in the roots table no longer exists.
    Articles of such a root cannot be reparsed: the text is extracted from
    the stored HTML by the helper."""
    result: List[Root] = []
    for r in session.query(Root).all():
        try:
            helper = Fetcher._get_helper(r)
        except Exception:
            helper = None
        if helper is None:
            result.append(r)
    return result


class ArticleDescr:

    """Unit of work descriptor that is shipped between processes"""

    def __init__(self, seq: int, root: Root, url: str) -> None:
        self.seq = seq  # Sequence number
        self.root = root
        self.url = url


class Scraper:

    """The worker class that scrapes the known roots"""

    def __init__(self) -> None:
        logging.info("Initializing scraper instance")
        # If True, parse results are stored even if the reparse guard
        # in Article.parse() would refuse them (set by go())
        self._force = False

    def urls2fetch(self, root: Root, helper: Optional[ModuleType]) -> Set[str]:
        """Returns a set of URLs to fetch. If the scraper helper class has
        associated RSS feed URLs, these are used to acquire article URLs.
        Otherwise, the URLs are found by scraping the root website and
        searching for links to subpages."""

        fetch_set: Set[str] = set()
        feeds: Optional[List[str]] = None if helper is None else helper.feeds

        if feeds:
            for feed_url in feeds:
                logging.info(f"Fetching feed {feed_url}")
                try:
                    d = feedparser.parse(feed_url)
                except Exception as e:
                    logging.warning(f"Error fetching/parsing feed {feed_url}: {e}")
                    continue
                for entry in d.entries:
                    if entry.link and helper and not helper.skip_rss_entry(entry):
                        fetch_set.add(entry.link)

        else:
            # Fetch the root URL and scrape all child URLs
            # that refer to the same domain suffix
            logging.info(f"Fetching root {root.url}")

            # Read the HTML document at the root URL
            html_doc = Fetcher.raw_fetch_url(root.url)
            if not html_doc:
                logging.warning(f"Unable to fetch root {root.url}")
                return set()

            # Parse the HTML document
            soup = Fetcher.make_soup(html_doc)

            # Obtain the set of child URLs to fetch
            if soup:
                fetch_set = Fetcher.children(root, soup)
            else:
                fetch_set = set()

        return fetch_set

    def scrape_root(self, root: Root, helper: ModuleType) -> None:
        """Scrape a root URL"""

        t0 = time.time()

        fetch_set = self.urls2fetch(root, helper)

        # Add the children whose URLs we don't already have
        # stored in the scraper articles table
        with SessionContext() as session:
            for url in fetch_set:
                if helper and helper.skip_url(url):
                    # The helper doesn't want this URL
                    continue

                if url.startswith("http:") and ("https:" + url[5:]) in fetch_set:
                    # Don't fetch both http and https versions of the same article
                    continue

                # noinspection PyBroadException
                try:
                    article = ArticleRow(url=url, root_id=root.id)
                    # Leave article.scraped as NULL for later retrieval
                    session.add(article)
                    session.commit()
                except IntegrityError:
                    # Article URL already exists in database:
                    # roll back and continue
                    session.rollback()
                except Exception as e:
                    logging.warning(
                        f"Rollback due to exception when handling URL '{url}': {e}"
                    )
                    session.rollback()

        t1 = time.time()

        logging.info(
            "Root scrape of {0} completed in {1:.2f} seconds".format(str(root), t1 - t0)
        )

    def scrape_article(self, url: str, helper: ModuleType) -> None:
        """Scrape a single article, retrieving its HTML and metadata"""

        if helper.skip_url(url):
            logging.info(f"Skipping article {url}")
            return

        # Fetch the root URL and scrape all child URLs that refer
        # to the same domain suffix and we haven't seen before
        logging.info(f"Scraping article {url}")
        t0 = time.time()

        with SessionContext(commit=True) as session:
            a = Article.scrape_from_url(url, session)
            if a is not None and a.html:
                a.store(session)
                # Forget any earlier failures to fetch this article
                session.query(ScrapeFailure).filter(ScrapeFailure.url == url).delete(
                    synchronize_session="fetch"
                )
            else:
                # Nothing was fetched. Leave the article row as it is, and
                # note when to try again; storing the empty article would
                # detach it from its root, never to be scraped again.
                self.note_scrape_failure(session, url)

        t1 = time.time()
        logging.info("Scraping completed in {0:.2f} seconds".format(t1 - t0))

    # noinspection PyComparisonWithNone
    @staticmethod
    def unscraped_articles(session: Any, now: Optional[datetime] = None) -> Any:
        """Return a query for the articles that are to be fetched now"""
        now = now or datetime.now(timezone.utc)
        return (
            session.query(ArticleRow)
            .outerjoin(ScrapeFailure, ScrapeFailure.url == ArticleRow.url)
            .filter(ArticleRow.scraped == None)
            .filter(ArticleRow.root_id != None)
            # Skip articles that we failed to fetch earlier, until they
            # are due for another attempt; a NULL next_attempt means
            # that we have given up on them
            .filter(or_(ScrapeFailure.url == None, ScrapeFailure.next_attempt <= now))
        )

    @staticmethod
    def note_scrape_failure(
        session: Any, url: str, now: Optional[datetime] = None
    ) -> Optional[datetime]:
        """Record a failed attempt to fetch an article. Returns the time
        before which it will not be attempted again, or None if that was
        the last attempt."""
        now = now or datetime.now(timezone.utc)
        f = session.query(ScrapeFailure).filter(ScrapeFailure.url == url).one_or_none()
        if f is None:
            f = ScrapeFailure(url=url, first_failed=now, attempts=0)
            session.add(f)
        f.attempts += 1
        f.last_failed = now
        delay = scrape_retry_delay(f.attempts)
        f.next_attempt = None if delay is None else now + delay
        session.flush()
        if delay is None:
            logging.warning(
                f"Unable to fetch article {url}: giving up after {f.attempts} attempts"
            )
        else:
            logging.warning(
                f"Unable to fetch article {url} (attempt {f.attempts} of "
                f"{SCRAPE_MAX_ATTEMPTS}): trying again after {f.next_attempt:%Y-%m-%d %H:%M}"
            )
        return f.next_attempt

    def parse_article(self, seq: int, url: str, helper: ModuleType) -> None:
        """Parse a single article"""

        logging.info(f"[{seq}] Parsing article {url}")
        t0 = time.time()
        num_sentences = 0
        num_parsed = 0
        refused = False

        # Load the article
        with SessionContext(commit=True) as session:
            a = Article.load_from_url(url, session)
            if a is not None:
                refused = not a.parse(session, force=self._force)
                num_sentences = a.num_sentences
                num_parsed = a.num_parsed

        t1 = time.time()
        if refused:
            # The details were logged by Article.parse()
            logging.info(
                f"[{seq}] Reparse refused, existing parse kept "
                f"({num_parsed}/{num_sentences} sentences)"
            )
            return
        logging.info(
            "[{3}] Parsing of {2}/{1} sentences completed in {0:.2f} seconds".format(
                t1 - t0, num_sentences, num_parsed, seq
            )
        )

    def _scrape_single_root(self, r: Root) -> None:
        """Single root scraper that will be called by a process within a
        multiprocessing pool"""
        if r.domain.endswith(".local"):
            # We do not scrape .local roots
            return
        try:
            logging.info(f"Scraping root of {r.url} at {r.description}...")
            # Process a single top-level domain and root URL,
            # parsing child URLs that have not been seen before
            helper = Fetcher._get_helper(r)
            if helper:
                self.scrape_root(r, helper)
        except Exception as e:
            logging.warning(f"Exception when scraping root at {r.url}: {e!r}")

    def _scrape_single_article(self, d: ArticleDescr) -> None:
        """Single article scraper that will be called by a process within a
        multiprocessing pool"""
        try:
            helper = Fetcher._get_helper(d.root)
            if helper:
                self.scrape_article(d.url, helper)
        except Exception as e:
            logging.warning(
                "[{2}] Exception when scraping article at {0}: {1!r}".format(
                    d.url, e, d.seq
                )
            )
            if Settings.DEBUG:
                traceback.print_stack()

    def _parse_single_article(self, d: ArticleDescr) -> bool:
        """Single article parser that will be called by a process within a
        multiprocessing pool"""
        try:
            helper = Fetcher._get_helper(d.root)
            if helper:
                self.parse_article(d.seq, d.url, helper)
        except KeyboardInterrupt:
            logging.info("KeyboardInterrupt in _parse_single_article()")
            sys.exit(1)
        except MemoryError:
            # Nothing to do but give up on this process
            sys.exit(1)
        except Exception as e:
            logging.warning(
                "[{2}] Exception when parsing article at {0}: {1!r}".format(
                    d.url, e, d.seq
                )
            )
            # traceback.print_exc()
            # raise
        return True

    def go(
        self,
        reparse: bool = False,
        limit: int = 0,
        urls: Optional[str] = None,
        uuid: Optional[str] = None,
        numprocs: Optional[int] = None,
        force: bool = False,
    ):
        """Run a scraping pass from all roots in the scraping database"""
        # Only an explicit list of articles can be forced past the reparse guard
        self._force = force and (urls is not None or uuid is not None)
        # NB: this call also creates the Fast_Parser instance (Article._parser)
        # here in the parent, before any parser pool is forked below. The
        # workers inherit it and Article.get_parser() returns it at once;
        # without it, every worker of every chunk would build its own parser
        # (~1 s each). Keep it ahead of the pools.
        version = Article.parser_version()
        cnt = 0

        with SessionContext(commit=True) as session:
            # Use a multiprocessing pool to parse the articles.
            # Let the pool work on chunks of articles, recycling the
            # processes after each chunk to contain memory creep.
            # Default to using as many processes as there are CPUs
            CPU_COUNT = numprocs or cpu_count() or 1

            if urls is None and uuid is None and not reparse:
                # Go through the roots and scrape them, inserting into the articles table

                def iter_roots():
                    """Iterate the roots to be scraped"""
                    for r in session.query(Root).filter(Root.scrape == True).all():
                        yield r

                # Use a multiprocessing pool to scrape the roots

                with _FORK_CTX.Pool(CPU_COUNT) as pool:
                    try:
                        for _ in pool.imap_unordered(
                            self._scrape_single_root, iter_roots()
                        ):
                            pass
                    except Exception as e:
                        logging.warning(f"Caught exception: {e}")
                    pool.close()
                    pool.join()

                # noinspection PyComparisonWithNone
                def iter_unscraped_articles() -> Iterable[ArticleDescr]:
                    """Go through any unscraped articles and scrape them"""
                    # Note that the query(ArticleRow) below cannot be directly changed
                    # to query(ArticleRow.root, ArticleRow.url) since
                    # ArticleRow.root is a joined subrecord
                    seq = 0
                    for a in self.unscraped_articles(session).yield_per(100):
                        yield ArticleDescr(seq, a.root, a.url)
                        seq += 1

                # Use a multiprocessing pool to scrape the articles

                with _FORK_CTX.Pool(CPU_COUNT) as pool:
                    try:
                        for _ in pool.imap_unordered(
                            self._scrape_single_article, iter_unscraped_articles()
                        ):
                            pass
                    except Exception as e:
                        logging.warning(f"Caught exception: {e}")
                    pool.close()
                    pool.join()

            # noinspection PyComparisonWithNone
            def iter_unparsed_articles(
                reparse: bool, limit: int
            ) -> Iterable[ArticleDescr]:
                """Go through articles to be parsed"""
                # Fetch 100 rows at a time
                # Note that the query(ArticleRow) below cannot be directly changed
                # to query(ArticleRow.root, ArticleRow.url) since
                # ArticleRow.root is a joined subrecord
                q = session.query(ArticleRow).filter(ArticleRow.scraped != None)
                if reparse:
                    # Reparse articles that were originally parsed with an older
                    # grammar and/or parser version
                    q = q.filter(
                        cast(str, ArticleRow.parser_version) < version
                    ).order_by(ArticleRow.parsed)
                    # Leave out the articles of roots that have no usable
                    # scrape helper. Parsing them fails every time, which
                    # leaves their rows untouched, so they would stay at the
                    # head of this oldest-first queue and use up a part of
                    # the limit on every run without ever getting anywhere.
                    no_helper = roots_without_helper(session)
                    if no_helper:
                        logging.warning(
                            "Not reparsing articles of roots without a usable "
                            "scrape helper: {0}".format(
                                ", ".join(str(r.domain) for r in no_helper)
                            )
                        )
                        q = q.filter(
                            ArticleRow.root_id.notin_([r.id for r in no_helper])
                        )
                    # Skip articles whose reparse was already refused under
                    # this parser version (see Article.parse()). Their rows
                    # are left untouched, so they would otherwise stay at the
                    # head of this oldest-first queue and be selected again
                    # on every run. They get another try with each new parser
                    # version, or at once if their refusal row is deleted,
                    # e.g. after the scrape helper has been fixed.
                    q = q.filter(
                        ~exists().where(
                            and_(
                                ReparseRefusal.url == ArticleRow.url,
                                ReparseRefusal.parser_version == version,
                            )
                        )
                    )
                else:
                    # Only parse articles that have no parse tree
                    q = q.filter(ArticleRow.tree == None)
                q = q.filter(ArticleRow.root_id != None).yield_per(100)
                if limit > 0:
                    # Impose a limit on the query, if given
                    q = q.limit(limit)
                for seq, a in enumerate(q):
                    yield ArticleDescr(seq, a.root, a.url)

            def iter_urls(urls: str) -> Iterable[ArticleDescr]:
                """Iterate through the text file whose name is given in urls"""
                seq = 0
                with open(urls, "r") as f:
                    for url in f:
                        url = url.strip()
                        if url:
                            a = (
                                session.query(ArticleRow)
                                .filter(ArticleRow.url == url)
                                .one_or_none()
                            )
                            if a is not None:
                                # Found the article: yield it
                                yield ArticleDescr(seq, a.root, a.url)
                                seq += 1

            def iter_uuid(uuid: str) -> Iterable[ArticleDescr]:
                """Reparse a single article having the given UUID"""
                a = (
                    session.query(ArticleRow)
                    .filter(ArticleRow.id == uuid)
                    .one_or_none()
                )
                if a is not None:
                    # Found the article: yield it
                    yield ArticleDescr(0, a.root, a.url)

            # Distribute the load between the CPUs, although never exceeding
            # 100 articles per CPU per process cycle
            if limit > 0:
                CHUNK_SIZE = min(100 * CPU_COUNT, limit)
            else:
                CHUNK_SIZE = 100 * CPU_COUNT
            if uuid is not None:
                g = iter_uuid(uuid)
                limit = 0
            elif urls is not None:
                g = iter_urls(urls)
                limit = 0
            else:
                g = iter_unparsed_articles(reparse, limit)
            while True:
                adlist: List[ArticleDescr] = []
                lcnt = 0
                for ad in g:
                    adlist.append(ad)
                    lcnt += 1
                    if lcnt == CHUNK_SIZE or (0 < limit <= cnt + lcnt):
                        break
                if lcnt:
                    # Run garbage collection to minimize common memory footprint
                    gc.collect()
                    logging.info(f"Parser processes forking, chunk of {lcnt} articles")
                    with _FORK_CTX.Pool(CPU_COUNT) as pool:
                        try:
                            for _ in pool.imap_unordered(
                                self._parse_single_article, adlist
                            ):
                                pass
                        except Exception as e:
                            logging.warning(f"Caught exception: {e}")
                        pool.close()
                        pool.join()
                    cnt += lcnt
                    logging.info(
                        "Parser processes joined, chunk of {0} articles parsed, "
                        "total {1}".format(lcnt, cnt)
                    )
                if lcnt < CHUNK_SIZE:
                    break

        # Return the total number of articles parsed
        return cnt

    @staticmethod
    def stats():
        """Return statistics from the scraping database"""

        # pylint: disable=no-member
        db = SessionContext.db

        q = "select count(*) from articles;"

        result = db.execute(q).fetchall()[0]

        num_articles = result[0]

        q = "select count(*) from articles where scraped is not null;"

        result = db.execute(q).fetchall()[0]

        num_scraped = result[0]

        q = "select count(*) from articles where tree is not null;"

        result = db.execute(q).fetchall()[0]

        num_parsed = result[0]

        q = "select count(*) from articles where tree is not null and num_sentences > 1;"

        result = db.execute(q).fetchall()[0]

        num_parsed_over_1 = result[0]

        logging.info(
            "Num_articles is {0}, scraped {1}, parsed {2}, "
            "parsed with >1 sentence {3}".format(
                num_articles, num_scraped, num_parsed, num_parsed_over_1
            )
        )

        q = (
            "select sum(num_sentences) as sent, sum(num_parsed) as parsed "
            "from articles where tree is not null and num_sentences > 1;"
        )

        result = db.execute(q).fetchall()[0]

        num_sentences = result[0] or 0  # Result of query can be None
        num_sent_parsed = result[1] or 0

        logging.info(
            "Num_sentences is {0}, num_sent_parsed is {1}, ratio is {2:.1f}%".format(
                num_sentences,
                num_sent_parsed,
                (100.0 * (num_sent_parsed / num_sentences)) if num_sentences else 0,
            )
        )


def scrape_articles(
    reparse: bool = False,
    limit: int = 0,
    urls: Optional[str] = None,
    uuid: Optional[str] = None,
    numprocs: Optional[int] = None,
    force: bool = False,
):
    # Create kwargs dict that will be passed to Scraper.go()
    kwargs = dict(locals())

    logging.info("------ Greynir starting scrape -------")
    if uuid is not None:
        logging.info("Parsing single article with UUID {0}".format(uuid))
    elif urls is not None:
        logging.info("URLs read from: {0}".format(urls))
    else:
        ncpus = numprocs or cpu_count()
        logging.info(
            "Limit: {0}, reparse: {1}, processes/CPU cores: {2}".format(
                limit, reparse, ncpus
            )
        )
    t0 = time.time()
    count = 0

    try:
        sc = Scraper()
        try:
            count = sc.go(**kwargs)
            # Successful finish: print stats
            sc.stats()
        except KeyboardInterrupt:
            # Terminate process upon Ctrl+C
            logging.info("KeyboardInterrupt: exiting process")
            # sys.exit(1)
        except Exception as e:
            logging.warning("Scraper terminated with exception {0}".format(e))
    finally:
        pass

    t1 = time.time()
    logging.info("{1} articles parsed in {0:.1f} minutes".format((t1 - t0) / 60, count))
    if count:
        logging.info("Average: {0:.2f} seconds per article".format((t1 - t0) / count))

    logging.info("------ Scrape completed -------")


__doc__ = """

    Greynir - Natural language processing for Icelandic

    Scraper module

    Usage:
        python scraper.py [options]

    Options:
        -h, --help: Show this help text
        -i, --init: Initialize the scraper database, if required
        -r, --reparse: Reparse the oldest previously parsed articles
        -u filename, --urls=filename: Reparse the URLs listed in the given file
        -d uuid, --uuid=filename: Reparse the article having the given UUID
        -l N, --limit=N: Limit parsing session to N articles (default 10)
        -n N, --numprocs=N: Use at most N processes for parsing
        -f, --force: With --urls or --uuid, store the new parse even if it
            has far fewer sentences than the existing one (which the
            reparse guard otherwise refuses). Use only for articles whose
            existing parse is known to be wrong, e.g. bloated by page
            furniture that a corrected scrape helper now leaves out.

    If --reparse is not specified, the scraper will read all previously
    unseen articles from the root domains and then proceed to parse any
    unparsed articles (up to a limit, if given).

"""


class Usage(Exception):
    def __init__(self, msg: str) -> None:
        self.msg = msg


def main(argv: Optional[List[str]] = None):
    """Guido van Rossum's pattern for a Python main function"""

    if argv is None:
        argv = sys.argv
    try:
        try:
            opts, _ = getopt.getopt(
                argv[1:],
                "hirbfl:u:d:n:",
                [
                    "help",
                    "init",
                    "reparse",
                    "debug",
                    "limit=",
                    "urls=",
                    "uuid=",
                    "numprocs=",
                    "force",
                ],
            )
        except getopt.error as msg:
            raise Usage(str(msg))
        init = False
        # !!! DEBUG default limit on number of articles to parse, unless otherwise specified
        limit = 10
        reparse = False
        urls: Optional[str] = None
        uuid: Optional[str] = None
        numprocs: Optional[int] = None
        debug = False
        force = False

        def parse_int(a: Union[int, str]) -> Optional[int]:
            try:
                return int(a)
            except ValueError:
                return None

        # Process options
        for o, a in opts:
            if o in ("-h", "--help"):
                print(__doc__)
                sys.exit(0)
            elif o in ("-i", "--init"):
                # Initialize database (without overwriting existing data)
                init = True
            elif o in ("-b", "--debug"):
                # Run in debug mode
                debug = True
            elif o in ("-r", "--reparse"):
                # Reparse already parsed articles, oldest first
                reparse = True
            elif o in ("-l", "--limit"):
                # Maximum number of articles to parse
                limit = parse_int(a)
                if not limit:
                    raise Usage(f"Invalid limit: {a}")
            elif o in ("-u", "--urls"):
                # Text file with list of URLs
                urls = a
            elif o in ("-d", "--uuid"):
                # UUID of a single article to reparse
                uuid = a
            elif o in ("-f", "--force"):
                # Bypass the reparse guard (with --urls or --uuid only)
                force = True
            elif o in ("-n", "--numprocs"):
                # Max number of processes to fork when parsing
                # (default: use all CPU cores)
                numprocs = parse_int(a)

        # Set logging format
        logging.basicConfig(
            format="%(asctime)s %(levelname)s:%(message)s", level=logging.INFO
        )

        # Read the configuration settings file
        try:
            Settings.read("config/Greynir.conf")
            # Don't run the scraper in debug mode unless --debug is specified
            Settings.DEBUG = debug
        except ConfigError as e:
            print("Configuration error: {0}".format(e), file=sys.stderr)
            return 2

        if force and urls is None and uuid is None:
            raise Usage("--force requires --urls or --uuid")

        if init:
            # Initialize the scraper database
            init_roots()
        else:
            # Run the scraper
            scrape_articles(
                reparse=reparse,
                limit=limit,
                urls=urls,
                uuid=uuid,
                numprocs=numprocs,
                force=force,
            )

    except Usage as err:
        print(err.msg, file=sys.stderr)
        print("For help use --help", file=sys.stderr)
        return 2

    finally:
        SessionContext.cleanup()
        Article.cleanup()

    # Completed with no error
    return 0


if __name__ == "__main__":
    # pylint: disable=import-error
    if os.environ.get("GREYNIR_ATTACH_PTVSD"):
        # Attach to the VSCode PTVSD debugger, enabling remote debugging via SSH
        # Note that you will probably also need to change the multiprocessing
        # import to import multiprocessing.dummy
        import ptvsd  # type: ignore

        cast(Any, ptvsd).enable_attach()
        cast(
            Any, ptvsd
        ).wait_for_attach()  # Blocks execution until debugger is attached
        ptvsd_attached = True
        print("Attached to PTVSD")
    else:
        ptvsd_attached = False

    sys.exit(main())
