"""

    Greynir: Natural language processing for Icelandic

    Article class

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


    This module contains a class modeling an article originating
    from a scraped web page.

"""

from typing import (
    Iterator,
    Mapping,
    Optional,
    List,
    Dict,
    Any,
    Tuple,
    Union,
    cast,
    TYPE_CHECKING,
)

import json
import logging
import uuid
from datetime import datetime, timezone
from collections import Counter, defaultdict

from sqlalchemy.orm.query import Query as SqlQuery
from sqlalchemy.sql.expression import func

from tokenizer import __version__ as tokenizer_version
from tokenizer import correct_spaces

from reynir import TOK, Tok
from reynir.bintokenizer import TokenDict
from reynir.fastparser import Fast_Parser, ParseForestDumper
from reynir.incparser import IncrementalParser
from reynir.simpletree import SimpleTree

from db import Session, SessionContext, DataError, desc
from db.models import Article as ArticleRow, Word, Root, ReparseRefusal

from fetcher import Fetcher
from tree import Tree
from tree.util import TreeUtility, WordTuple, PgsList
from settings import Settings, NoIndexWords


if TYPE_CHECKING:
    from queries.builtin import RegisterType


# We don't bother parsing sentences that have more than 90 tokens,
# since they may require lots of memory (>16 GB) and take
# minutes to parse
MAX_SENTENCE_TOKENS = 90

# A reparse of an article that already has parsed sentences is refused if the
# fresh result has no parsed sentences at all, or fewer than this fraction of
# the sentences already stored. See Article.parse().
REPARSE_MIN_SENTENCE_RATIO = 0.5


def _now() -> datetime:
    """Return the current time in UTC"""
    return datetime.now(timezone.utc)


class Article:

    """An Article represents a new article typically scraped from a web site,
    as it is tokenized, parsed and stored in the Greynir database."""

    _parser: Optional[Fast_Parser] = None

    @classmethod
    def _init_class(cls) -> None:
        """Initialize class attributes"""
        if cls._parser is None:
            cls._parser = Fast_Parser(verbose=False)  # Don't emit diagnostic messages

    @classmethod
    def cleanup(cls) -> None:
        if cls._parser is not None:
            cls._parser.cleanup()
            cls._parser = None

    @classmethod
    def get_parser(cls) -> Fast_Parser:
        if cls._parser is None:
            cls._init_class()
        assert cls._parser is not None
        return cls._parser

    @classmethod
    def reload_parser(cls) -> None:
        """Force reload of a fresh parser instance"""
        cls._parser = None
        cls._init_class()

    @classmethod
    def parser_version(cls) -> str:
        """Return the current grammar timestamp + parser version"""
        cls._init_class()
        assert cls._parser is not None
        return cls._parser.version

    def __init__(self, uuid: Optional[str] = None, url: Optional[str] = None) -> None:
        self._uuid = uuid
        self._url = url
        self._heading = ""
        self._author = ""
        self._timestamp = _now()
        self._authority = 1.0
        self._scraped: Optional[datetime] = None
        self._parsed: Optional[datetime] = None
        self._processed: Optional[datetime] = None
        self._indexed: Optional[datetime] = None
        self._scr_module: Optional[str] = None
        self._scr_class: Optional[str] = None
        self._scr_version: Optional[str] = None
        self._parser_version: Optional[str] = None
        self._num_tokens: Optional[int] = None
        self._num_sentences = 0
        self._num_parsed = 0
        self._ambiguity = 1.0
        self._html: Optional[str] = None
        self._tree: Optional[str] = None
        self._root_id: Optional[int] = None
        self._root_domain: Optional[str] = None
        self._helper = None
        self._tokens: Optional[str] = None  # JSON string
        # The tokens themselves: Lists of paragraphs of sentences
        # (which are lists of TokenDicts)
        self._raw_tokens: Optional[List[List[List[TokenDict]]]] = None
        self._text: Optional[str] = None  # The article text
        # The individual word stems, in a dictionary
        self._words: Optional[Dict[WordTuple, int]] = None

    @classmethod
    def _init_from_row(cls, ar: ArticleRow) -> "Article":
        """Initialize a fresh Article instance from a database row object"""
        a = cls(uuid=str(ar.id or ""))
        a._url = ar.url
        a._heading = ar.heading
        a._author = ar.author
        a._timestamp = ar.timestamp
        a._authority = ar.authority
        a._scraped = ar.scraped
        a._parsed = ar.parsed
        a._processed = ar.processed
        a._indexed = ar.indexed
        a._scr_module = ar.scr_module
        a._scr_class = ar.scr_class
        a._scr_version = ar.scr_version
        a._parser_version = ar.parser_version
        assert a._num_tokens is None
        a._num_sentences = ar.num_sentences
        a._num_parsed = ar.num_parsed
        a._ambiguity = ar.ambiguity
        a._html = ar.html
        a._tree = ar.tree
        a._tokens = ar.tokens
        assert a._raw_tokens is None
        a._root_id = ar.root_id
        ar_root = cast(Any, ar).root
        a._root_domain = ar_root.domain if ar_root else None
        return a

    @classmethod
    def _init_from_scrape(
        cls, url: Optional[str], enclosing_session: Optional[Session] = None
    ) -> Optional["Article"]:
        """Scrape an article from its URL"""
        if url is None:
            return None
        a = cls(url=url)
        with SessionContext(enclosing_session) as session:
            # Obtain a helper corresponding to the URL
            html, metadata, helper = Fetcher.fetch_url_html(url, session)
            if html is None:
                return a
            a._html = html
            if metadata is not None:
                a._heading = metadata.heading
                a._author = metadata.author
                a._timestamp = metadata.timestamp
                a._authority = metadata.authority
            a._scraped = _now()
            if helper is not None:
                helper = cast(Any, helper)
                a._scr_module = helper.scr_module
                a._scr_class = helper.scr_class
                a._scr_version = helper.scr_version
                a._root_id = helper.root_id
                a._root_domain = helper.domain
            return a

    @classmethod
    def load_from_url(
        cls, url: str, enclosing_session: Optional[Session] = None
    ) -> Optional["Article"]:
        """Load or scrape an article, given its URL"""
        with SessionContext(enclosing_session) as session:
            ar = session.query(ArticleRow).filter(ArticleRow.url == url).one_or_none()
            if ar is not None:
                return cls._init_from_row(ar)
            # Not found in database: attempt to fetch
            return cls._init_from_scrape(url, session)

    @classmethod
    def scrape_from_url(
        cls, url: str, enclosing_session: Optional[Session] = None
    ) -> Optional["Article"]:
        """Force fetch of an article, given its URL"""
        with SessionContext(enclosing_session) as session:
            ar = session.query(ArticleRow).filter(ArticleRow.url == url).one_or_none()
            a = cls._init_from_scrape(url, session)
            if a is not None and ar is not None:
                # This article already existed in the database,
                # so note its UUID
                a._uuid = ar.id
            return a

    @classmethod
    def load_from_uuid(
        cls, uuid: str, enclosing_session: Optional[Session] = None
    ) -> Optional["Article"]:
        """Load an article, given its UUID"""
        with SessionContext(enclosing_session) as session:
            try:
                ar = (
                    session.query(ArticleRow)
                    .filter(ArticleRow.id == uuid)
                    .one_or_none()
                )
            except DataError:
                # Probably wrong UUID format
                ar = None
            return None if ar is None else cls._init_from_row(ar)

    def person_names(self) -> Iterator[str]:
        """A generator yielding all person names in an article token stream"""
        if self._raw_tokens is None and self._tokens:
            # Lazy generation of the raw tokens from the JSON rep
            self._raw_tokens = json.loads(self._tokens)
        if self._raw_tokens:
            for p in self._raw_tokens:
                for sent in p:
                    for t in sent:
                        if t.get("k") == TOK.PERSON:
                            # The full name of the person is in the v field
                            yield cast(str, t.get("v", ""))

    def entity_names(self) -> Iterator[str]:
        """A generator for entity names from an article token stream"""
        if self._raw_tokens is None and self._tokens:
            # Lazy generation of the raw tokens from the JSON rep
            self._raw_tokens = json.loads(self._tokens)
        if self._raw_tokens:
            for p in self._raw_tokens:
                for sent in p:
                    for t in sent:
                        if t.get("k") == TOK.ENTITY:
                            # The entity name
                            yield t.get("x", "")

    def gen_text(self) -> Iterator[str]:
        """A generator for text from an article token stream"""
        if self._raw_tokens is None and self._tokens:
            # Lazy generation of the raw tokens from the JSON rep
            self._raw_tokens = json.loads(self._tokens)
        if self._raw_tokens:
            for p in self._raw_tokens:
                has_sent = False
                for sent in p:
                    has_token = False
                    for t in sent:
                        x = t.get("x", "")
                        if x:
                            yield x
                            has_token = True
                    if has_token:
                        has_sent = True
                if has_sent:
                    yield "\n"

    def text(self) -> str:
        """Return the text of the article as a string"""
        s = " ".join(self.gen_text())
        return "\n".join(correct_spaces(p) for p in s.split("\n"))

    def create_register(
        self, session: Session, all_names: bool = False
    ) -> "RegisterType":
        """Create a name register dictionary for this article"""
        from queries.builtin import (
            add_name_to_register,
            add_entity_to_register,
            RegisterType,
        )

        register: RegisterType = {}

        for name in self.person_names():
            add_name_to_register(name, register, session, all_names=all_names)
        # Add register of entity names
        for name in self.entity_names():
            add_entity_to_register(name, register, session, all_names=all_names)
        return register

    def _store_words(self, session: Session) -> None:
        """Store word stems"""
        assert session is not None
        # Delete previously stored words for this article
        w = cast(Any, Word).table()
        session.execute(w.delete().where(Word.article_id == self._uuid))
        # Index the words by storing them in the words table
        if self._words:
            for word, cnt in self._words.items():
                if word.cat not in NoIndexWords.CATEGORIES_TO_INDEX:
                    # We do not index closed word categories and non-distinctive constructs
                    continue
                if (word.stem, word.cat) in NoIndexWords.SET:
                    # Specifically excluded from indexing in Greynir.conf (Main.conf)
                    continue
                if len(word.stem) > Word.MAX_WORD_LEN:
                    # Shield the database from too long words
                    continue
                # Interesting word: let's index it
                w = Word(article_id=self._uuid, stem=word.stem, cat=word.cat, cnt=cnt)
                session.add(w)

    def _parse(
        self, enclosing_session: Optional[Session] = None, verbose: bool = False
    ) -> None:
        """Parse the article content to yield parse trees and annotated token list"""
        with SessionContext(enclosing_session) as session:
            # Convert the content soup to a token iterable (generator)
            toklist: Union[List[Tok], Iterator[Tok], None]
            if not self._url or not self._html:
                toklist = []
            else:
                toklist = Fetcher.tokenize_html(self._url, self._html, session)
                if toklist is None:
                    toklist = []
                else:
                    toklist = list(toklist)

            bp = self.get_parser()
            ip = IncrementalParser(bp, toklist, verbose=verbose)

            # List of paragraphs containing a list of sentences containing
            # token lists for sentences in string dump format
            # (1-based paragraph and sentence indices)
            pgs: PgsList = []

            # Dict of parse trees in string dump format,
            # stored by sentence index (1-based)
            trees: Dict[int, str] = dict()

            # Word stem dictionary, indexed by (stem, cat)
            words: Dict[WordTuple, int] = defaultdict(int)
            num_sent = 0

            for p in ip.paragraphs():
                pgs.append([])

                for sent in p.sentences():
                    num_sent += 1
                    num_tokens = len(sent)

                    # We don't attempt to parse very long sentences (>85 tokens)
                    # since they are memory intensive (>16 GB) and may take
                    # minutes to process
                    if Settings.DEBUG:
                        print(f"#{num_sent:03} ({num_tokens:3}) {sent.text}")
                    if num_tokens <= MAX_SENTENCE_TOKENS and sent.parse():
                        assert sent.tree is not None
                        # Obtain a text representation of the parse tree
                        token_dicts = TreeUtility.dump_tokens(
                            sent.tokens, sent.tree, words=words
                        )
                        # Create a verbose text representation of
                        # the highest scoring parse tree
                        tree = ParseForestDumper.dump_forest(
                            sent.tree, token_dicts=token_dicts
                        )
                        # Add information about the sentence tree's score
                        # and the number of tokens
                        trees[num_sent] = "\n".join(
                            ["C{0}".format(sent.score), "L{0}".format(num_tokens), tree]
                        )
                    else:
                        # Error, sentence too long or no parse:
                        # add an error index entry for this sentence
                        if num_tokens > MAX_SENTENCE_TOKENS:
                            # Set the error index at the first
                            # token outside the maximum limit
                            eix = MAX_SENTENCE_TOKENS
                        else:
                            eix = sent.err_index
                        token_dicts = TreeUtility.dump_tokens(
                            sent.tokens, None, error_index=eix
                        )
                        trees[num_sent] = "E{0}".format(eix)

                    pgs[-1].append(token_dicts)

            # parse_time = ip.parse_time

            self._parsed = _now()
            self._parser_version = "{0}/{1}".format(bp.version, tokenizer_version)
            self._num_tokens = ip.num_tokens
            self._num_sentences = ip.num_sentences
            self._num_parsed = ip.num_parsed
            self._ambiguity = ip.ambiguity

            # Make one big JSON string for the paragraphs, sentences and tokens
            self._raw_tokens = pgs or []
            self._tokens = json.dumps(pgs, separators=(",", ":"), ensure_ascii=False)

            # Keep the bag of words (stem, category, count for each word)
            self._words = words

            # Create a tree representation string out of
            # all the accumulated parse trees
            self._tree = "".join(
                "S{0}\n{1}\n".format(key, val) for key, val in trees.items()
            )

    def store(self, enclosing_session: Optional[Session] = None) -> bool:
        """Store an article in the database, inserting it or updating"""
        with SessionContext(enclosing_session, commit=True) as session:
            if self._uuid is None:
                # Insert a new row
                self._uuid = str(uuid.uuid1())
                ar = ArticleRow(
                    id=self._uuid,
                    url=self._url,
                    root_id=self._root_id,
                    heading=self._heading,
                    author=self._author,
                    timestamp=self._timestamp,
                    authority=self._authority,
                    scraped=self._scraped,
                    parsed=self._parsed,
                    processed=self._processed,
                    indexed=self._indexed,
                    scr_module=self._scr_module,
                    scr_class=self._scr_class,
                    scr_version=self._scr_version,
                    parser_version=self._parser_version,
                    num_sentences=self._num_sentences,
                    num_parsed=self._num_parsed,
                    ambiguity=self._ambiguity,
                    html=self._html,
                    tree=self._tree,
                    tokens=self._tokens,
                )
                # Delete any existing rows with the same URL
                ar_table = cast(Any, ArticleRow).table()
                session.execute(ar_table.delete().where(ArticleRow.url == self._url))
                # Add the new row with a fresh UUID
                session.add(ar)
                # Store the word stems occurring in the article
                self._store_words(session)
                # Offload the new data from Python to PostgreSQL
                session.flush()
                return True

            # Update an already existing row by UUID
            ar: Optional[ArticleRow] = (
                session.query(ArticleRow)
                .filter(ArticleRow.id == self._uuid)
                .one_or_none()
            )
            if ar is None:
                # UUID not found: something is wrong here...
                return False

            # Update the columns
            # UUID is immutable
            assert self._url
            ar.url = self._url
            ar.root_id = self._root_id
            ar.heading = self._heading
            ar.author = self._author
            ar.timestamp = self._timestamp
            ar.authority = self._authority
            ar.scraped = self._scraped
            ar.parsed = self._parsed
            ar.processed = self._processed
            ar.indexed = self._indexed
            ar.scr_module = self._scr_module
            ar.scr_class = self._scr_class
            ar.scr_version = self._scr_version
            ar.parser_version = self._parser_version
            ar.num_sentences = self._num_sentences
            ar.num_parsed = self._num_parsed
            ar.ambiguity = self._ambiguity
            ar.html = self._html
            ar.tree = self._tree
            ar.tokens = self._tokens
            # If the article has been parsed, update the index of word stems
            # (This may cause all stems for the article to be deleted, if
            # there are no successfully parsed sentences in the article)
            self._store_words(session)
            # Offload the new data from Python to PostgreSQL
            session.flush()

        return True

    def prepare(
        self,
        enclosing_session: Optional[Session] = None,
        verbose: bool = False,
        reload_parser: bool = False,
    ) -> None:
        """Prepare the article for display.
        If it's not already tokenized and parsed, do it now."""
        with SessionContext(enclosing_session, commit=True) as session:
            if self._tree is None or self._tokens is None:
                if reload_parser:
                    # We need a parse: Make sure we're using the newest grammar
                    self.reload_parser()
                self._parse(session, verbose=verbose)
                if self._tree is not None or self._tokens is not None:
                    # Store the updated article in the database
                    self.store(session)

    # The attributes that _parse() overwrites
    _PARSE_STATE = (
        "_parsed",
        "_parser_version",
        "_num_tokens",
        "_num_sentences",
        "_num_parsed",
        "_ambiguity",
        "_raw_tokens",
        "_tokens",
        "_words",
        "_tree",
    )

    @staticmethod
    def reparse_is_degraded(
        old_sentences: int, old_parsed: int, new_sentences: int, new_parsed: int
    ) -> bool:
        """Return True if a fresh parse result should not be allowed to
        replace an existing one.

        A reparse re-extracts the article text from the stored HTML with the
        current scrape helper. If the helper no longer matches the markup of
        that HTML, it yields nothing, or only page chrome such as a header or
        a navigation menu -- which tokenizes into a few sentences and may even
        parse. Either way the result is much shorter than what we have, while
        a legitimate reparse hardly changes the sentence count at all."""
        if old_parsed <= 0:
            # Nothing parsed to protect
            return False
        if new_parsed <= 0:
            # We had parse trees; now there are none
            return True
        return new_sentences < old_sentences * REPARSE_MIN_SENTENCE_RATIO

    @staticmethod
    def _sentence_key(texts: Iterator[str]) -> str:
        """Return the letters and digits of a sentence, given the texts of its
        tokens. Token boundaries differ between tokenizer versions, and the
        punctuation in stored tokens is normalized ('...' becomes an ellipsis
        character), so neither can be relied upon to compare sentences."""
        return "".join(ch for txt in texts for ch in txt if ch.isalnum())

    @classmethod
    def _count_sentences_in(
        cls, tokens: Optional[str], texts: Mapping[str, int]
    ) -> int:
        """Return how many of the sentences in a JSON token string are among
        the given texts, matching each text no more often than it occurs"""
        found = Counter(
            cls._sentence_key(t.get("x", "") for t in sent)
            for pg in json.loads(tokens or "[]")
            for sent in pg
        )
        return sum(min(cnt, texts.get(text, 0)) for text, cnt in found.items())

    def _boilerplate_sentences(self, session: Session) -> Dict[str, int]:
        """Return the sentences, with their number of occurrences, of those
        parts of the stored HTML that the scrape helper knows to be
        boilerplate. The sentences are in the form given by _sentence_key()."""
        helper = Fetcher.helper_for(session, self._url) if self._url else None
        soup = Fetcher.make_soup(self._html, helper) if self._html else None
        if helper is None or soup is None:
            return {}
        texts: Dict[str, int] = Counter()
        for tag in cast(Any, helper).get_boilerplate(soup):
            toklist = list(Fetcher.to_tokens(tag, enclosing_session=session))
            # The sentences are split up in the same way as in _parse(),
            # but not parsed
            for p in IncrementalParser(self.get_parser(), toklist).paragraphs():
                for sent in p.sentences():
                    texts[self._sentence_key(t.txt for t in sent.tokens)] += 1
        return texts

    def _only_lost_boilerplate(
        self,
        session: Session,
        old_tokens: Optional[str],
        old_sentences: int,
        old_parsed: int,
    ) -> bool:
        """Return True if the result just produced by _parse(), which looks
        degraded, is fine once known boilerplate is left out of the count on
        both sides. A short article can have more sentences in a subscription
        box than in its text; without this, the guard would hold on to the box."""
        if self._num_parsed <= 0:
            return False
        texts = self._boilerplate_sentences(session)
        old_boilerplate = self._count_sentences_in(old_tokens, texts)
        if not old_boilerplate:
            return False
        return not self.reparse_is_degraded(
            old_sentences - old_boilerplate,
            old_parsed,
            self._num_sentences - self._count_sentences_in(self._tokens, texts),
            self._num_parsed,
        )

    def _refuse_reparse(
        self, session: Session, old_sentences: int, old_parsed: int
    ) -> None:
        """Log and record that the result just produced by _parse()
        is not being stored. Called before the previous state is restored."""
        helper = Fetcher.helper_for(session, self._url) if self._url else None
        logging.warning(
            "Reparse REFUSED for {0}: had {1}/{2} sentences parsed, the stored "
            "HTML now yields {3}/{4}. Keeping the existing parse; the scrape "
            "helper probably no longer matches this article's HTML.".format(
                self._url,
                old_parsed,
                old_sentences,
                self._num_parsed,
                self._num_sentences,
            )
        )
        # merge() makes this an upsert on the primary key (the URL)
        session.merge(
            ReparseRefusal(
                url=self._url,
                timestamp=_now(),
                # The parser's own version string, as returned by
                # Article.parser_version() and compared by scraper.py
                # --reparse; NOT self._parser_version, which has the
                # tokenizer version appended and would never match there
                parser_version=self.get_parser().version,
                scr_module=getattr(helper, "scr_module", None),
                scr_class=getattr(helper, "scr_class", None),
                scr_version=getattr(helper, "scr_version", None),
                old_sentences=old_sentences,
                old_parsed=old_parsed,
                new_sentences=self._num_sentences,
                new_parsed=self._num_parsed,
            )
        )
        session.flush()

    def parse(
        self,
        enclosing_session: Optional[Session] = None,
        verbose: bool = False,
        reload_parser: bool = False,
        force: bool = False,
    ) -> bool:
        """Force a parse of the article. Returns False if the article was
        already parsed and the new result was refused because it would have
        replaced the existing parse with a far smaller one or none at all;
        the article is then unchanged, both in memory and in the database.
        If force is True, the new result is stored even if it is far
        smaller; this is for articles whose existing parse is known to be
        bloated, for instance by page furniture that a corrected scrape
        helper now leaves out."""
        with SessionContext(enclosing_session, commit=True) as session:
            if reload_parser:
                # We need a parse: Make sure we're using the newest grammar
                self.reload_parser()
            # Note what we have, so that it can be protected
            old_sentences = self._num_sentences or 0
            old_parsed = (self._num_parsed or 0) if self._tree else 0
            saved = {attr: getattr(self, attr) for attr in self._PARSE_STATE}
            self._parse(session, verbose=verbose)
            if (
                not force
                and self.reparse_is_degraded(
                    old_sentences, old_parsed, self._num_sentences, self._num_parsed
                )
                and not self._only_lost_boilerplate(
                    session, saved["_tokens"], old_sentences, old_parsed
                )
            ):
                self._refuse_reparse(session, old_sentences, old_parsed)
                # Put the article object back as it was
                for attr, value in saved.items():
                    setattr(self, attr, value)
                return False
            if self._tree is not None or self._tokens is not None:
                # Store the updated article in the database
                self.store(session)
                if old_parsed > 0 and self._url:
                    # A successful reparse clears any earlier refusal
                    session.query(ReparseRefusal).filter(
                        ReparseRefusal.url == self._url
                    ).delete(synchronize_session="fetch")
        return True

    @property
    def url(self) -> Optional[str]:
        return self._url

    @property
    def uuid(self) -> Optional[str]:
        return self._uuid

    @property
    def heading(self) -> str:
        return self._heading

    @property
    def author(self) -> str:
        return self._author

    @property
    def timestamp(self) -> datetime:
        return self._timestamp

    @property
    def parsed(self) -> Optional[datetime]:
        return self._parsed

    @property
    def num_sentences(self) -> int:
        return self._num_sentences

    @property
    def num_parsed(self) -> int:
        return self._num_parsed

    @property
    def ambiguity(self) -> float:
        return self._ambiguity

    @property
    def root_domain(self):
        return self._root_domain

    @property
    def authority(self) -> float:
        return self._authority

    @property
    def html(self) -> Optional[str]:
        return self._html

    @property
    def tree(self) -> Optional[str]:
        return self._tree

    @property
    def tokens(self) -> Optional[str]:
        return self._tokens

    @property
    def num_tokens(self) -> int:
        """Count the tokens in the article and cache the result"""
        if self._num_tokens is None:
            if self._raw_tokens is None and self._tokens:
                self._raw_tokens = json.loads(self._tokens)
            cnt = 0
            if self._raw_tokens:
                for p in self._raw_tokens:
                    for sent in p:
                        cnt += len(sent)
            self._num_tokens = cnt
        return self._num_tokens

    @staticmethod
    def token_stream(
        limit: Optional[int] = None, skip_errors: bool = True
    ) -> Iterator[Optional[TokenDict]]:
        """Generator of a token stream consisting of `limit` sentences
        (or less) from the most recently parsed articles. After
        each sentence, None is yielded."""
        with SessionContext(commit=True, read_only=True) as session:
            q: SqlQuery[ArticleRow] = (
                session.query(ArticleRow.url, ArticleRow.parsed, ArticleRow.tokens)
                .filter(ArticleRow.tokens != None)
                .order_by(desc(ArticleRow.parsed))
                .yield_per(200)
            )

            count = 0
            for a in q:
                assert a is not None
                if not a.tokens:
                    continue
                doc = cast(PgsList, json.loads(a.tokens))
                for pg in doc:
                    for sent in pg:
                        if not sent:
                            continue
                        if skip_errors and any("err" in t for t in sent):
                            # Skip error sentences
                            continue
                        for t in sent:
                            # Yield the tokens
                            yield t
                        yield None  # End-of-sentence marker
                        # Are we done?
                        count += 1
                        if limit is not None and count >= limit:
                            return

    @staticmethod
    def sentence_stream(
        limit: Optional[int] = None,
        skip: Optional[int] = None,
        skip_errors: bool = True,
    ) -> Iterator[List[TokenDict]]:
        """Generator of a sentence stream consisting of `limit`
        sentences (or less) from the most recently parsed articles.
        Each sentence is a list of token dicts."""
        with SessionContext(commit=True, read_only=True) as session:
            q: SqlQuery[ArticleRow] = (
                session.query(ArticleRow.url, ArticleRow.parsed, ArticleRow.tokens)
                .filter(ArticleRow.tokens != None)
                .order_by(desc(ArticleRow.parsed))
                .yield_per(200)
            )

            count = 0
            skipped = 0
            for a in q:
                assert a is not None
                if not a.tokens:
                    continue
                doc = cast(PgsList, json.loads(a.tokens))
                for pg in doc:
                    for sent in pg:
                        if not sent:
                            continue
                        if skip_errors and any("err" in t for t in sent):
                            # Skip error sentences
                            continue
                        if skip is not None and skipped < skip:
                            # If requested, skip sentences from the front
                            # (useful for test set)
                            skipped += 1
                            continue
                        # Yield the sentence as a fresh token list
                        yield [t for t in sent]
                        # Are we done?
                        count += 1
                        if limit is not None and count >= limit:
                            return

    @classmethod
    def articles(
        cls, criteria: Mapping[str, Any], enclosing_session: Optional[Session] = None
    ) -> Iterator["Article"]:
        """Generator of Article objects from the database that
        meet the given criteria"""
        # The criteria are currently "timestamp", "author" and "domain",
        # as well as "order_by_parse" which if True indicates that the result
        # should be ordered with the most recently parsed articles first.
        with SessionContext(
            commit=True, read_only=True, session=enclosing_session
        ) as session:
            # Only fetch articles that have a parse tree
            q: SqlQuery[ArticleRow] = session.query(ArticleRow).filter(
                ArticleRow.tree != None
            )

            # timestamp is assumed to contain a tuple: (from, to)
            if criteria and "timestamp" in criteria:
                ts = criteria["timestamp"]
                q = q.filter(ArticleRow.timestamp >= ts[0]).filter(
                    ArticleRow.timestamp < ts[1]
                )

            if criteria and "author" in criteria:
                author = criteria["author"]
                q = q.filter(ArticleRow.author == author)

            if criteria and ("visible" in criteria or "domain" in criteria):
                # Need a join with Root for these criteria
                q = q.join(Root)
                if "visible" in criteria:
                    # Return only articles from roots with the specified visibility
                    visible = criteria["visible"]
                    assert isinstance(visible, bool)
                    q = q.filter(Root.visible == visible)
                if "domain" in criteria:
                    # Return only articles from the specified domain
                    domain = criteria["domain"]
                    assert isinstance(domain, str)
                    q = q.filter(Root.domain == domain)

            if criteria and criteria.get("order_by_parse"):
                # Order with newest parses first
                q = q.order_by(desc(ArticleRow.parsed))
            elif criteria and criteria.get("random"):
                q = q.order_by(func.random())

            parsed_after = criteria.get("parse_date_gt")
            if parsed_after is not None:
                q = q.filter(cast(datetime, ArticleRow.parsed) >= parsed_after)

            for arow in q.yield_per(500):
                yield cls._init_from_row(arow)

    @classmethod
    def all_matches(
        cls,
        criteria: Mapping[str, Any],
        pattern: str,
        enclosing_session: Optional[Session] = None,
    ) -> Iterator[Tuple["Article", int, SimpleTree]]:
        """Generator of SimpleTree objects (see matcher.py) from
        articles matching the given criteria and the pattern"""

        with SessionContext(
            commit=True, read_only=True, session=enclosing_session
        ) as session:
            # t0 = time.time()
            mcnt = acnt = tcnt = 0
            # print("Starting article loop")
            for a in cls.articles(criteria, enclosing_session=session):
                if a.tree is None:
                    continue
                acnt += 1
                tree = Tree(url=a.url or "", authority=a.authority)
                tree.load(a.tree)
                for ix, simple_tree in tree.simple_trees():
                    tcnt += 1
                    for match in simple_tree.all_matches(pattern):
                        yield (a, ix, match)
                        mcnt += 1
            # t1 = time.time()
            # print("{0} articles with {1} trees examined, {2} matches in {3:.2f} seconds"
            #     .format(acnt, tcnt, mcnt, t1-t0))
