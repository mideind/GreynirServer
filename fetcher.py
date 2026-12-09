"""

    Greynir: Natural language processing for Icelandic

    Fetcher module

    Copyright (C) 2023 Miðeind ehf.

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


    This module contains utility classes for web page fetching and tokenization.

"""

from typing import Any, Dict, Iterator, List, Optional, Set, Tuple, cast
from types import ModuleType

import os
import re
import importlib
import logging
from functools import lru_cache

import requests
import urllib.parse as urlparse
from urllib.error import HTTPError

from bs4 import BeautifulSoup, NavigableString, Tag  # type: ignore

from reynir import tokenize, Tok
from nertokenizer import recognize_entities

from db import SessionContext, Session
from safe_http import NonPublicAddressError, safe_get
from db.models import Root, Article as ArticleRow

# The HTML parser to use with BeautifulSoup
# _HTML_PARSER = "html5lib"
_HTML_PARSER = "html.parser"

# The user agent string that is sent when fetching URLs, unless the private
# file below says otherwise. It is public, here and in the logs of every site
# we have ever fetched from, so anybody can send it and it proves nothing
# about who a request comes from.
_USER_AGENT = "GreynirScraper (https://greynir.is)"

# A site that wants to recognize our scraper (to let it past a bot filter,
# say) can instead be sent a user agent of its own that is not in this
# repository: one containing a random token agreed with that site.
# Those are read from a file that is private to each installation, by default
# config/UserAgents.conf (see config/UserAgents.conf.example for the format).
# The file is not under version control and is not copied by deploy.sh.
_USER_AGENTS_FILE = os.environ.get("GREYNIR_USER_AGENTS_FILE") or os.path.join(
    os.path.dirname(os.path.realpath(__file__)), "config", "UserAgents.conf"
)


def _read_user_agents(path: str) -> Dict[str, str]:
    """Read a file of 'host = user agent' lines. The host '*' stands for all
    hosts that are not listed. Never logs the user agents themselves."""
    agents: Dict[str, str] = {}
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return agents
    except (OSError, UnicodeDecodeError) as e:
        logging.error(
            f"Unable to read user agents from {path}: {type(e).__name__}; "
            "using the default user agent for all hosts"
        )
        return agents
    for n, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        host, sep, agent = (x.strip() for x in line.partition("="))
        host = host.lower().strip(".")
        if (
            not sep
            or not host
            or not agent
            or not all(" " <= c <= "~" for c in agent)
            or any(c.isspace() or c in "/:@" for c in host)
        ):
            logging.error(f"Ignoring malformed line {n} in {path}")
            continue
        agents[host] = agent
    return agents


@lru_cache(maxsize=1)
def _user_agents() -> Dict[str, str]:
    return _read_user_agents(_USER_AGENTS_FILE)


def user_agent_for(url: str) -> str:
    """Return the user agent string to send when fetching the given URL"""
    agents = _user_agents()
    try:
        parts = urlparse.urlsplit(url)
        host = (parts.hostname or "").lower().strip(".")
    except ValueError:
        return agents.get("*", _USER_AGENT)
    # A user agent that is specific to a host is a secret shared with that
    # host. It is sent only to the host itself and its subdomains, and only
    # over HTTPS, where nobody in between can read it.
    if parts.scheme.lower() == "https":
        while host:
            if host in agents:
                return agents[host]
            host = host.partition(".")[2]
    return agents.get("*", _USER_AGENT)


class Fetcher:
    """The worker class that scrapes the known roots"""

    # HTML tags that we explicitly don't want to look at
    _EXCLUDE_TAGS = frozenset(["script", "audio", "video", "style"])

    # HTML tags that typically denote blocks (DIV-like),
    # not inline constructs (SPAN-like)
    _BLOCK_TAGS = frozenset(
        [
            "p",
            "h1",
            "h2",
            "h3",
            "h4",
            "div",
            "main",
            "article",
            "header",
            "section",
            "table",
            "thead",
            "tbody",
            "tr",
            "td",
            "ul",
            "li",
            "form",
            "option",
            "input",
            "label",
            "figure",
            "figcaption",
            "footer",
        ]
    )

    _INLINE_BLOCK_TAGS = frozenset(["span"])  # Inserted with whitespace

    _WHITESPACE_TAGS = frozenset(["img"])  # Inserted as whitespace

    _BREAK_TAGS = frozenset(["br", "hr"])  # Cause paragraph breaks at outermost level

    # Cache of instantiated scrape helpers
    _helpers: Dict[str, ModuleType] = dict()

    def __init__(self):
        """No instances are supposed to be created of this class"""
        assert False

    class TextList:

        """Accumulates raw text blocks as a flat list of paragraphs.

        The result is a sequence of balanced, non-nested [[...]]
        paragraph markers. This form must be maintained strictly:
        the tokenizer only recognizes '[[' at the start of a text
        chunk, ']]' at its end, and exact ']][[' splits in between.
        A marker in any other position - for instance when inline
        text occurs as a sibling of block elements - is tokenized
        as literal bracket punctuation, which then leaks into
        stored parses and the displayed article text."""

        def __init__(self) -> None:
            self._paragraphs: List[str] = []
            # Text fragments of the paragraph being accumulated
            self._current: List[str] = []
            self._in_para = False
            self._white = False

        def append(self, w: str) -> None:
            if not self._in_para:
                if w.isspace():
                    # Whitespace alone doesn't open a new paragraph
                    return
                self._in_para = True
            self._current.append(w)
            self._white = False

        def append_whitespace(self) -> None:
            if self._in_para and not self._white:
                self._current.append(" ")
                self._white = True

        def begin(self) -> None:
            """Enter a block element: any open paragraph ends here,
            so that inline text preceding the block gets its own
            paragraph instead of orphaning the block's markers"""
            self._close()

        def end(self) -> None:
            """Exit a block element: close the paragraph, if any"""
            self._close()

        def insert_break(self) -> None:
            """Used to cut paragraphs at <br> and <hr> tags"""
            self._close()

        def _close(self) -> None:
            """Complete the paragraph currently being accumulated"""
            if self._in_para:
                text = "".join(self._current)
                # Eliminate soft hyphen and zero width space characters
                text = re.sub("\u00AD|\u200B", "", text)
                # Eliminate consecutive whitespace
                text = re.sub(r"\s+", " ", text).strip()
                # Collapse literal bracket runs in the content itself;
                # they would otherwise be indistinguishable from
                # paragraph markers
                text = re.sub(r"\[\[+", "[", text)
                text = re.sub(r"\]\]+", "]", text)
                if text:
                    self._paragraphs.append(text)
                self._current = []
                self._in_para = False
            self._white = False

        def result(self) -> str:
            """Return the accumulated result as a string"""
            self._close()
            parts: List[str] = []
            for p in self._paragraphs:
                # Content that starts with '[' or ends with ']' would fuse
                # with the enclosing markers; pad with a space to keep
                # the markers recognizable
                head = " " if p.startswith("[") else ""
                tail = " " if p.endswith("]") else ""
                parts.append("[[" + head + p + tail + "]]")
            return "".join(parts)

    @staticmethod
    def extract_text(soup: Optional[Tag], result: "Fetcher.TextList") -> None:
        """Append the human-readable text found in an HTML soup
        to the result TextList"""
        if soup is None:
            return
        for t in soup.children:
            if type(t) is NavigableString:
                # Text content node
                result.append(cast(str, t))
            elif isinstance(t, NavigableString):
                # Comment, CDATA or other text data: ignore
                pass
            elif not isinstance(t, Tag):
                pass
            elif t.name in Fetcher._BREAK_TAGS:
                result.insert_break()
                # html.parser (erroneously) nests content inside
                # <br> and <hr> tags
                Fetcher.extract_text(t, result)
            elif t.name in Fetcher._WHITESPACE_TAGS:
                # Tags that we interpret as whitespace, such as <img>
                result.append_whitespace()
                # html.parser nests content inside <img> tags if
                # they are not explicitly closed
                Fetcher.extract_text(t, result)
            elif t.name in Fetcher._BLOCK_TAGS:
                # Nested block tag
                result.begin()  # Begin block
                Fetcher.extract_text(t, result)
                result.end()  # End block
            elif t.name in Fetcher._INLINE_BLOCK_TAGS:
                # Put whitespace around the inline block
                # so that words don't run together
                result.append_whitespace()
                Fetcher.extract_text(t, result)
                result.append_whitespace()
            elif t.name not in Fetcher._EXCLUDE_TAGS:
                # Non-block tag
                Fetcher.extract_text(t, result)

    @staticmethod
    def to_tokens(
        soup: Tag, enclosing_session: Optional[Session] = None
    ) -> Iterator[Tok]:
        """Convert an HTML soup root into a parsable token stream"""

        # Extract the text content of the HTML into a list
        tlist = Fetcher.TextList()
        Fetcher.extract_text(soup, tlist)
        text = tlist.result()

        # Tokenize the resulting text, returning a generator
        token_stream = tokenize(text)
        return recognize_entities(token_stream, enclosing_session=enclosing_session)

    @classmethod
    def raw_fetch_url(cls, url: str) -> Optional[str]:
        """Low-level fetch of an URL, returning a decoded string"""
        html_doc = None
        try:
            # Normal external HTTP/HTTPS fetch
            # The URL may come from a user of the web server: only
            # fetch from public addresses (see safe_http.py). The user
            # agent is chosen for each host in a redirect chain.
            r = safe_get(url, timeout=10, user_agent=user_agent_for)
            # pylint: disable=no-member
            if r.status_code == requests.codes.ok:
                html_doc = r.text
            else:
                logging.warning(f"HTTP status {r.status_code} for URL {url}")

        except NonPublicAddressError as e:
            logging.warning(f"{e} (URL {url})")
            html_doc = None
        except requests.exceptions.TooManyRedirects as e:
            logging.warning(f"TooManyRedirects: {e} for URL {url}")
            html_doc = None
        except requests.exceptions.ConnectionError as e:
            logging.error(f"ConnectionError: {e} for URL {url}")
            html_doc = None
        except requests.exceptions.ChunkedEncodingError as e:
            logging.error(f"ChunkedEncodingError: {e} for URL {url}")
            html_doc = None
        except HTTPError as e:
            logging.error(f"HTTPError: {e} for URL {url}")
            html_doc = None
        except UnicodeEncodeError as e:
            logging.error(f"Exception when opening URL {url}: {e}")
            html_doc = None
        except UnicodeDecodeError as e:
            logging.error(f"Exception when decoding HTML of {url}: {e}")
            html_doc = None
        except requests.exceptions.RequestException as e:
            # Timeouts, invalid URLs and such
            logging.warning(f"{type(e).__name__}: {e} for URL {url}")
            html_doc = None
        return html_doc

    @classmethod
    def _get_helper(cls, root: Root) -> Optional[ModuleType]:
        """Return a scrape helper instance for the given root"""
        # Obtain an instance of a scraper helper class for this root
        assert root.scr_module is not None
        assert root.scr_class is not None
        helper_id = root.scr_module + "." + root.scr_class
        if helper_id in Fetcher._helpers:
            # Already instantiated a helper: get it
            helper = Fetcher._helpers[helper_id]
        else:
            # Dynamically instantiate a new helper class instance
            mod = importlib.import_module(root.scr_module)
            helper_class = getattr(mod, root.scr_class, None) if mod else None
            helper = helper_class(root) if helper_class else None
            if not helper:
                logging.error(f"Unable to instantiate helper {helper_id}")
            else:
                Fetcher._helpers[helper_id] = helper
        return helper

    @staticmethod
    def make_soup(doc: str, helper: Optional[ModuleType] = None) -> Optional[Tag]:
        """Convert a document to a soup, using the helper if available"""
        if helper is None:
            soup = BeautifulSoup(doc, _HTML_PARSER) if doc else None
            if soup is None or soup.html is None:
                return None
        else:
            soup = helper.make_soup(doc) if doc else None
        return soup

    @classmethod
    def tokenize_html(
        cls, url: str, html: str, enclosing_session: Optional[Session] = None
    ) -> Optional[Iterator[Tok]]:
        """Convert HTML into a token iterable (generator)"""
        with SessionContext(enclosing_session) as session:
            helper = cls.helper_for(session, url)
            soup = Fetcher.make_soup(html, helper)
            content: Optional[Tag]
            if soup is None or soup.html is None:
                content = None
            elif helper is None:
                content = soup.html.body
            else:
                content = cast(Any, helper).get_content(soup)
            # Convert the content soup to a token iterable (generator)
            return (
                Fetcher.to_tokens(content, enclosing_session=session)
                if content
                else None
            )

    @staticmethod
    def children(root: Root, soup: Tag) -> Set[str]:
        """Return a set of child URLs within a HTML soup,
        relative to the given root"""
        # Establish the root URL base parameters
        root_s = urlparse.urlsplit(root.url)
        root_url = urlparse.urlunsplit(root_s)
        root_url_slash = urlparse.urlunsplit(
            (root_s.scheme, root_s.netloc, "/", root_s.query, "")
        )
        # Collect all interesting <a> tags from the soup and obtain their href-s:
        fetch: Set[str] = set()
        for link in soup.find_all("a"):
            href: Optional[str] = link.get("href")
            if not href:
                continue
            # Split the href into its components
            s = urlparse.urlsplit(href)
            if s.scheme and s.scheme not in {"http", "https"}:
                # Not HTTP
                continue
            if s.netloc and not (
                s.netloc == root.domain or s.netloc.endswith("." + root.domain)
            ):
                # External domain - we're not interested
                continue
            # Seems to be a bug in urllib: fragments are put into the
            # path if there is no canonical path
            newpath = s.path
            if newpath.startswith("#") or newpath.startswith("/#"):
                newpath = ""
            if not newpath and not s.query:
                # No meaningful path info present
                continue
            # Make sure the newpath is properly urlencoded
            if newpath:
                newpath = urlparse.quote(newpath)
            # Fill in missing stuff from the root URL base parameters
            newurl = (
                s.scheme or root_s.scheme,
                s.netloc or root_s.netloc,
                newpath,
                s.query,
                "",
            )
            # Make a complete new URL to fetch
            url = urlparse.urlunsplit(newurl)
            if url in {root_url, root_url_slash}:
                # Exclude the root URL
                continue
            # Looks legit: add to the fetch set
            fetch.add(url)
        return fetch

    @classmethod
    def helper_for(cls, session: Session, url: str) -> Optional[ModuleType]:
        """Return a scrape helper for the root of the given url"""
        s = urlparse.urlsplit(url)
        root: Optional[Root] = None
        # Find which root this URL belongs to, if any
        r: Root
        for r in session.query(Root).all():
            root_s = urlparse.urlsplit(r.url)
            # Find the root of the domain, i.e. www.ruv.is -> ruv.is
            root_domain = ".".join(root_s.netloc.split(".")[-2:])
            # This URL belongs to a root if the domain (netloc) part
            # ends with the root domain
            if s.netloc == root_domain or s.netloc.endswith("." + root_domain):
                root = r
                break
        # Obtain a scrape helper for the root, if any
        return cls._get_helper(root) if root else None

    # noinspection PyComparisonWithNone
    @classmethod
    def find_article(
        cls, url: str, enclosing_session: Optional[Session] = None
    ) -> Optional[ArticleRow]:
        """Return a scraped article object, if found, else None"""
        article = None
        with SessionContext(enclosing_session, commit=True) as session:
            article = (
                session.query(ArticleRow)
                .filter_by(url=url)
                .filter(ArticleRow.scraped != None)
                .one_or_none()
            )
        return article

    # noinspection PyComparisonWithNone
    @classmethod
    def is_known_url(cls, url: str, session: Optional[Session] = None) -> bool:
        """Return True if the URL has already been scraped"""
        return cls.find_article(url, session) is not None

    @classmethod
    def fetch_article(
        cls, url: str, enclosing_session: Optional[Session] = None
    ) -> Tuple[Optional[ArticleRow], Any, Optional[Tag]]:
        """Fetch a previously scraped article, returning
        a tuple (article, metadata, content) or None if error"""

        with SessionContext(enclosing_session) as session:
            article = cls.find_article(url, session)
            if article is None:
                return (None, None, None)

            html_doc = article.html
            if not html_doc:
                return (None, None, None)

            helper = cls.helper_for(session, url)
            # Parse the HTML
            soup = Fetcher.make_soup(html_doc, helper)
            if soup is None or soup.html is None:
                logging.warning(f"Fetcher.fetch_article({url}): No soup")
                return (None, None, None)

            # Obtain the metadata and the content from the resulting soup
            metadata = cast(Any, helper).get_metadata(soup) if helper else None
            content = cast(Any, helper).get_content(soup) if helper else soup.html.body
            return (article, metadata, content)

    @classmethod
    def fetch_url(
        cls, url: str, enclosing_session: Optional[Session] = None
    ) -> Optional[Tuple[Any, Optional[Tag]]]:
        """Fetch a URL using the scraping mechanism, returning
        a tuple (metadata, content) or None if error"""

        with SessionContext(enclosing_session) as session:
            helper = cls.helper_for(session, url)

            html_doc: Optional[str] = None
            if helper is None or not hasattr(helper, "fetch_url"):
                # Do a straight HTTP fetch
                html_doc = cls.raw_fetch_url(url)
            else:
                # Hand off to the helper
                html_doc = cast(Any, helper).fetch_url(url)

            if not html_doc:
                return None

            # Parse the HTML
            soup = Fetcher.make_soup(html_doc, helper)
            if soup is None or soup.html is None:
                logging.warning(f"Fetcher.fetch_url({url}): No soup or no soup.html")
                return None

            # Obtain the metadata and the content from the resulting soup
            metadata = cast(Any, helper).get_metadata(soup) if helper else None
            content: Optional[Tag] = (
                cast(Any, helper).get_content(soup) if helper else soup.html.body
            )
            return (metadata, content)

    @classmethod
    def fetch_url_html(
        cls, url: str, enclosing_session: Optional[Session] = None
    ) -> Tuple[Optional[str], Any, Optional[ModuleType]]:
        """Fetch a URL using the scraping mechanism, returning
        a tuple (html, metadata, helper) or None if error"""

        html_doc, metadata, helper = None, None, None

        with SessionContext(enclosing_session) as session:
            html_doc: Optional[str] = None
            helper = cls.helper_for(session, url)
            if helper is None or not hasattr(helper, "fetch_url"):
                # Do a straight HTTP fetch
                html_doc = cls.raw_fetch_url(url)
            else:
                # Hand off to the helper
                html_doc = cast(Any, helper).fetch_url(url)

            if not html_doc:
                return (None, None, None)

            # Parse the HTML
            soup = Fetcher.make_soup(html_doc, helper)
            if soup is None:
                logging.warning(f"Fetcher.fetch_url_html({url}): No soup")
                return (None, None, None)

            # Obtain the metadata from the resulting soup
            metadata = cast(Any, helper).get_metadata(soup) if helper else None

        return (html_doc, metadata, helper)
