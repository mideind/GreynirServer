"""

    Greynir: Natural language processing for Icelandic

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


    Tests for the user agent strings that the scraper sends: per-host
    strings from a private file, which must not leak to other hosts.

"""

from typing import Any, Dict, Iterator, List, Tuple

import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest

basepath, _ = os.path.split(os.path.realpath(__file__))
mainpath = os.path.join(basepath, "..")
if mainpath not in sys.path:
    sys.path.insert(0, mainpath)

import fetcher  # noqa
import safe_http  # noqa
from fetcher import Fetcher, user_agent_for  # noqa
from safe_http import safe_get  # noqa

DEFAULT = "GreynirScraper (https://greynir.is)"
SECRET = "GreynirScraper/2 (https://greynir.is; s3cr3t-token)"


@pytest.fixture
def agents(monkeypatch: pytest.MonkeyPatch) -> Dict[str, str]:
    """Stand-in for the contents of config/UserAgents.conf"""
    d: Dict[str, str] = {}
    monkeypatch.setattr(fetcher, "_user_agents", lambda: d)
    return d


def test_default_without_file(agents: Dict[str, str]):
    # Nothing configured: the public default goes to everybody, as before
    for url in ("https://www.mbl.is/frettir/", "http://example.com", "", "http://[x"):
        assert user_agent_for(url) == DEFAULT


def test_host_matching(agents: Dict[str, str]):
    agents.update({"mbl.is": SECRET, "k100.mbl.is": "K100"})
    assert user_agent_for("https://mbl.is/") == SECRET
    assert user_agent_for("https://www.mbl.is/frettir/?a=1") == SECRET
    assert user_agent_for("https://WWW.MBL.IS./x") == SECRET
    assert user_agent_for("https://www.mbl.is:443/x") == SECRET
    # The most specific entry wins
    assert user_agent_for("https://k100.mbl.is/x") == "K100"
    # Other hosts get the default, however much they look alike
    for url in (
        "https://visir.is/",
        "https://notmbl.is/",
        "https://mbl.is.example.com/",
        "https://example.com/mbl.is",
        "https://example.com/?u=https://mbl.is/",
        "https://mbl.is@example.com/",
        "https://example.com#@mbl.is/",
    ):
        assert user_agent_for(url) == DEFAULT, url
    # A per-host user agent is a secret: never sent in the clear
    assert user_agent_for("http://www.mbl.is/frettir/") == DEFAULT
    # A replacement default applies to all other requests
    agents["*"] = "Other"
    assert user_agent_for("http://www.mbl.is/") == "Other"
    assert user_agent_for("https://visir.is/") == "Other"
    assert user_agent_for("https://www.mbl.is/") == SECRET


def test_read_file(tmp_path: Path, caplog: pytest.LogCaptureFixture):
    read = fetcher._read_user_agents  # type: ignore
    assert read(str(tmp_path / "missing.conf")) == {}
    assert not caplog.records  # A missing file is the normal case
    p = tmp_path / "UserAgents.conf"
    p.write_text(
        "# Comment\n"
        "\n"
        f"  MBL.is = {SECRET}  \n"
        "* = Other = default\n"
        "no separator here\n"
        "empty.is =\n"
        "= no host\n"
        "https://scheme.is = X\n"
        "unicode.is = Greynir — scraper\n",
        encoding="utf-8",
    )
    assert read(str(p)) == {"mbl.is": SECRET, "*": "Other = default"}
    # The four bad lines are reported by number, without their content
    assert len(caplog.records) == 5
    assert "s3cr3t" not in caplog.text and "no separator" not in caplog.text
    # An unreadable file falls back to the default
    assert read(str(tmp_path)) == {}


class _Handler(BaseHTTPRequestHandler):
    """Records the user agent of each request; redirects /redirect?<url>"""

    seen: List[Tuple[str, str]] = []

    def do_GET(self) -> None:
        _Handler.seen.append(
            (str(self.server.server_address[0]), self.headers.get("User-Agent", ""))
        )
        if self.path.startswith("/redirect?"):
            self.send_response(302)
            self.send_header("Location", self.path.split("?", 1)[1])
            self.end_headers()
            return
        body = b"<html><body><p>hello</p></body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def servers(monkeypatch: pytest.MonkeyPatch) -> Iterator[List[str]]:
    """Two local web servers on different addresses, taken to be public"""
    real = safe_http.is_public_address
    monkeypatch.setattr(
        safe_http,
        "is_public_address",
        lambda addr: addr in ("127.0.0.1", "127.0.0.2") or real(addr),
    )
    _Handler.seen = []
    servers = [HTTPServer((addr, 0), _Handler) for addr in ("127.0.0.1", "127.0.0.2")]
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        yield [f"http://{s.server_address[0]}:{s.server_port}" for s in servers]
    finally:
        for s in servers:
            s.shutdown()


def _by_host(url: str) -> str:
    # By the host only: these URLs carry other URLs in their query strings
    return SECRET if urlsplit(url).hostname == "127.0.0.1" else DEFAULT


def test_user_agent_does_not_follow_redirects(servers: List[str]):
    ours, other = servers
    # The site that knows the secret user agent redirects elsewhere:
    # the other host gets the default, and coming back, we get ours again
    url = f"{ours}/redirect?{other}/redirect?{ours}/page"
    r = safe_get(url, timeout=5, user_agent=_by_host)
    assert r.status_code == 200 and len(r.history) == 2
    assert _Handler.seen == [
        ("127.0.0.1", SECRET),
        ("127.0.0.2", DEFAULT),
        ("127.0.0.1", SECRET),
    ]
    # A foreign URL (given by a user of the web server, say) that
    # redirects to the site does not learn the secret either
    _Handler.seen = []
    safe_get(f"{other}/redirect?{ours}/page", timeout=5, user_agent=_by_host)
    assert _Handler.seen == [("127.0.0.2", DEFAULT), ("127.0.0.1", SECRET)]
    # Without a user agent function, headers are sent as given
    _Handler.seen = []
    safe_get(f"{ours}/redirect?{other}/page", timeout=5, headers={"User-Agent": "X"})
    assert _Handler.seen == [("127.0.0.1", "X"), ("127.0.0.2", "X")]


def test_fetcher_sends_user_agent(
    servers: List[str], monkeypatch: pytest.MonkeyPatch, agents: Dict[str, str]
):
    assert Fetcher.raw_fetch_url(servers[0] + "/page")
    assert _Handler.seen == [("127.0.0.1", DEFAULT)]
    # The fetcher asks user_agent_for() about every hop
    monkeypatch.setattr(fetcher, "user_agent_for", _by_host)
    _Handler.seen = []
    assert Fetcher.raw_fetch_url(f"{servers[0]}/redirect?{servers[1]}/page")
    assert _Handler.seen == [("127.0.0.1", SECRET), ("127.0.0.2", DEFAULT)]
