#!/usr/bin/env python3
"""

    Greynir: Natural language processing for Icelandic

    Utility to correct stored titles of persons

    Copyright (C) 2026 Miðeind ehf.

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


    Extracts the titles of persons again, with the current rules in
    processors/persons.py, for articles that have titles in the persons table,
    and corrects the rows that differ. The nightly reparse does this as well,
    but it parses every article again, which takes months. This program uses
    the parse trees that are already stored.

    By default, nothing is written to the database. The program then shows
    what it would do, and runs in READ ONLY transactions to be sure.

    Differences from 'processor.py --force --processor=persons':

      * Only articles that have titles are read, and only rows that differ
        are written.
      * Article.processed is left alone. It tells which reparsed articles
        still need to be processed, by all processors and not just this one.
      * Rows keep their timestamps, as the news haven't become any newer.

    Articles without a stored tree are skipped, and their titles kept.

    Usage, from the repository root, with the pipeline's environment:

        # Show what would be corrected in 5,000 random articles
        GREYNIR_DB_HOST=greynir.is venv/bin/python tools/fix_person_titles.py \\
            --sample 5000 --log /tmp/titles.jsonl

        # Correct everything, but stop before the reparse starts at 05:07
        GREYNIR_DB_HOST=greynir.is venv/bin/python tools/fix_person_titles.py \\
            --write --log ~/titles.jsonl --until 04:45

    The log has one line for each article that changes, with its rows before and
    after, so that a correction can be undone. When the program stops, it prints
    the --after argument that makes the next run continue from there.

"""

from typing import Any, Dict, Iterator, List, NamedTuple, Optional, Tuple

import argparse
import contextlib
import io
import json
import os
import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from multiprocessing import get_context

# Allow running from the tools directory as well as the repository root
basepath, _ = os.path.split(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(basepath, ".."))

from sqlalchemy import text  # noqa: E402

from db import Session, SessionContext  # noqa: E402
from db.models import Article, Person  # noqa: E402
from processors import persons  # noqa: E402
from tree import Tree  # noqa: E402

# How many articles a worker process gets at a time
CHUNK_SIZE = 50

# What the processor finds out about a person: name, title, title_lc, gender
Entry = Tuple[str, str, str, str]


class Row(NamedTuple):
    """A row in the persons table"""

    id: int
    entry: Entry


class Correction(NamedTuple):
    """What has to be done to the rows of an article"""

    url: str
    update: List[Tuple[Row, Entry]]
    delete: List[Row]
    insert: List[Entry]

    def __bool__(self) -> bool:
        return bool(self.update or self.delete or self.insert)


class CollectingSession:
    """Stands in for a database session, and keeps the rows that
    the processor adds instead of writing them"""

    def __init__(self) -> None:
        self.entries: List[Entry] = []

    def execute(self, *args: Any, **kwargs: Any) -> None:
        """The processor only uses this to delete the previous rows"""

    def add(self, p: Any) -> None:
        self.entries.append((p.name, p.title, p.title_lc, p.gender))


def extract(url: str, tree_string: str) -> List[Entry]:
    """Run the persons processor on a stored tree"""
    tree = Tree(url, 1.0)
    tree.load(tree_string)
    collected = CollectingSession()
    # The processor prints every name that it finds
    with contextlib.redirect_stdout(io.StringIO()):
        tree.process(collected, persons)  # type: ignore
    return collected.entries


def stored_rows(session: Session, url: str, lock: bool = False) -> List[Row]:
    q = (
        "select id, name, title, title_lc, gender from persons "
        "where article_url = :url order by id"
    )
    result = session.execute(text(q + (" for update" if lock else "")), {"url": url})
    return [Row(r[0], (r[1], r[2], r[3], r[4])) for r in result]


def compare(url: str, rows: List[Row], entries: List[Entry]) -> Correction:
    """Find the smallest correction that turns the stored rows into the entries"""
    missing = Counter(entries)
    wrong: List[Row] = []
    for row in rows:
        if missing[row.entry] > 0:
            missing[row.entry] -= 1
        else:
            wrong.append(row)
    # Counter.elements() keeps the order in which the entries were found,
    # which is also the order of the rows
    remaining = list(missing.elements())
    correction = Correction(url, [], [], [])
    for row in wrong:
        # Rows are updated if there is something to replace them with
        # for the same person
        entry = next((e for e in remaining if e[0] == row.entry[0]), None)
        if entry is None:
            correction.delete.append(row)
        else:
            remaining.remove(entry)
            correction.update.append((row, entry))
    correction.insert.extend(remaining)
    return correction


def apply(correction: Correction, seen: List[Row]) -> bool:
    """Write a correction to the database, unless the article's
    rows have changed since we read them"""
    values = "name = :name, title = :title, title_lc = :title_lc, gender = :gender"

    def params(entry: Entry) -> Dict[str, Any]:
        return dict(zip(("name", "title", "title_lc", "gender"), entry))

    with SessionContext(commit=True) as session:
        if stored_rows(session, correction.url, lock=True) != seen:
            return False
        for entry in correction.insert:
            # Taken from a row that is there already, so this must come first
            session.execute(
                text(
                    "insert into persons (id, article_url, name, title, title_lc, "
                    "gender, authority, timestamp) "
                    "select nextval('persons_id_seq'), article_url, :name, :title, "
                    ":title_lc, :gender, authority, timestamp "
                    "from persons where id = :id"
                ),
                dict(params(entry), id=seen[0].id),
            )
        for row, entry in correction.update:
            session.execute(
                text("update persons set {0} where id = :id".format(values)),
                dict(params(entry), id=row.id),
            )
        for row in correction.delete:
            session.execute(
                text("delete from persons where id = :id"), {"id": row.id}
            )
    return True


def handle(job: Tuple[str, bool]) -> Tuple[str, str, Optional[Correction]]:
    """Handle one article in a worker process. Returns its URL, what
    became of it, and the correction if there was one."""
    url, write = job
    try:
        with SessionContext(read_only=True) as session:
            tree = session.query(Article.tree).filter(Article.url == url).scalar()
            if not tree:
                return url, "no tree", None
            rows = stored_rows(session, url)
        correction = compare(url, rows, extract(url, tree))
        if not correction:
            return url, "unchanged", None
        if write and not apply(correction, rows):
            return url, "changed by others", None
        return url, "corrected", correction
    except Exception as e:
        # One bad tree must not stop the others, but it is counted and shown
        print("{0}: {1!r}".format(url, e), file=sys.stderr)
        return url, "failed", None


def urls_with_titles(sample: int, after: str) -> List[str]:
    """The articles to look at, in a fixed order so that a run can be continued"""
    q = "select distinct article_url from persons where article_url > :after "
    if sample:
        q = "select article_url from ({0}) u order by random() limit :n".format(q)
    else:
        q += "order by article_url"
    with SessionContext(read_only=True) as session:
        args = {"after": after, "n": sample} if sample else {"after": after}
        return [r[0] for r in session.execute(text(q), args)]


def deadline(until: Optional[str]) -> Optional[datetime]:
    """The next time that the clock shows the given time"""
    if not until:
        return None
    now = datetime.now()
    t = datetime.strptime(until, "%H:%M")
    end = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
    return end if end > now else end + timedelta(days=1)


def as_json(c: Correction) -> str:
    return json.dumps(
        {
            "url": c.url,
            "update": [[row.id, row.entry, entry] for row, entry in c.update],
            "delete": [[row.id, row.entry] for row in c.delete],
            "insert": c.insert,
        },
        ensure_ascii=False,
    )


def show(title: str, lines: List[str], n: int) -> None:
    """Show a random sample of the lines"""
    print("\n{0}: {1}".format(title, len(lines)))
    for line in random.sample(lines, min(n, len(lines))):
        print("   ", line)


def run(jobs: List[Tuple[str, bool]], workers: int) -> Iterator[Any]:
    # A fresh interpreter for each worker, as database
    # connections can't be shared between processes
    with get_context("spawn").Pool(workers) as pool:
        yield from pool.imap(handle, jobs, chunksize=CHUNK_SIZE)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Correct stored titles of persons, using the stored parse trees"
    )
    parser.add_argument("--write", action="store_true", help="write to the database")
    parser.add_argument("--log", help="file to append corrections to, as JSON lines")
    parser.add_argument("--sample", type=int, default=0, help="N random articles only")
    parser.add_argument("--after", default="", help="continue after this URL")
    parser.add_argument("--until", metavar="HH:MM", help="stop at this time")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--show", type=int, default=25, help="examples of each kind")
    args = parser.parse_args()
    if args.write and not args.log:
        parser.error("--write needs --log, so that corrections can be undone")

    end = deadline(args.until)
    urls = urls_with_titles(args.sample, args.after)
    print("{0} articles have titles".format(len(urls)), flush=True)

    outcomes: Counter = Counter()
    changed: List[str] = []
    removed: List[str] = []
    added: List[str] = []
    search_only = 0
    last = args.after
    stopped = False
    log = open(args.log, "a", encoding="utf-8") if args.log else None
    results = run([(url, args.write) for url in urls], args.workers)
    try:
        for done, (url, outcome, c) in enumerate(results, start=1):
            outcomes[outcome] += 1
            last = url
            if c is not None:
                if log is not None:
                    print(as_json(c), file=log, flush=True)
                for row, new in c.update:
                    if row.entry[:2] == new[:2]:
                        search_only += 1
                    else:
                        changed.append(
                            "{0} | {1} => {2}".format(new[0], row.entry[1], new[1])
                        )
                removed += ["{0} | {1}".format(*row.entry) for row in c.delete]
                added += ["{0} | {1}".format(*entry) for entry in c.insert]
            if done % 10000 == 0:
                print("{0} done".format(done), flush=True)
            if end is not None and datetime.now() >= end:
                stopped = done < len(urls)
                break
    finally:
        # Ends the worker processes
        results.close()  # type: ignore
        if log is not None:
            log.close()

    print("\nArticles:", dict(outcomes))
    print("Titles where only title_lc or gender changes:", search_only)
    show("Titles changed", changed, args.show)
    show("Titles removed", removed, args.show)
    show("Titles added", added, args.show)
    if stopped:
        print("\nStopped at {0}. Continue with --after '{1}'".format(args.until, last))
    if not args.write:
        print("\nThis was a dry run. Nothing was written.")
    return 1 if outcomes["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
