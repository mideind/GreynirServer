"""Tests of the back end of the new site. Run them separately from those in tests/, as
importing it makes all database connections of the process read-only."""

from __future__ import annotations

from typing import Any

import os
import re
from threading import Thread

import pytest

import server
from backend import questions
from backend.inflection import as_written, find_entry
from backend.questions import NoAnswer, Quota, TooManyQuestions

NO_ARTICLE = "00000000-0000-0000-0000-000000000000"
ROUTES_TS = os.path.join(os.path.dirname(server.__file__), "web", "src", "routes.ts")


@pytest.fixture
def client(tmp_path: Any, monkeypatch: Any) -> Any:
    # The front end has not been built here
    (tmp_path / "index.html").write_text("<title>Greynir</title>")
    monkeypatch.setattr(server, "DIST", str(tmp_path))
    return server.app.test_client()


def test_quota_is_shared(tmp_path: Any) -> None:
    path = str(tmp_path / "quota.sqlite")
    # As in two processes
    one, other = (Quota(path, per_visitor=2, total=3) for _ in range(2))
    one.spend("a")
    other.spend("a")
    with pytest.raises(TooManyQuestions):
        one.spend("a")
    one.spend("b")
    with pytest.raises(TooManyQuestions):
        other.spend("c")


def test_quota_is_renewed(tmp_path: Any, monkeypatch: Any) -> None:
    quota = Quota(str(tmp_path / "quota.sqlite"), per_visitor=1, total=1)
    quota.spend("a")
    now = questions.time.time()
    monkeypatch.setattr(questions.time, "time", lambda: now + Quota.DAY + 1)
    quota.spend("a")


def test_quota_holds_when_many_ask_at_once(tmp_path: Any) -> None:
    quota = Quota(str(tmp_path / "quota.sqlite"), per_visitor=100, total=10)
    refused = []

    def spend() -> None:
        try:
            quota.spend("a")
        except TooManyQuestions:
            refused.append(1)

    threads = [Thread(target=spend) for _ in range(25)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(refused) == 15


@pytest.mark.parametrize("is_on", [False, True])
def test_gpt_is_only_asked_when_switched_on(is_on: bool, monkeypatch: Any) -> None:
    asked = []

    def no_answer(question: str) -> Any:
        raise NoAnswer

    def gpt(question: str) -> Any:
        asked.append(question)
        return dict(question=question, answer="svar")

    monkeypatch.setattr(questions, "own_answer", no_answer)
    monkeypatch.setattr(questions, "gpt_answer", gpt)
    monkeypatch.setattr(questions.QUOTA, "spend", lambda visitor: None)
    monkeypatch.setattr(questions, "USE_GPT", is_on)
    assert questions.ask("spurning", "a")["answer"] == ("svar" if is_on else None)
    assert len(asked) == is_on


def test_hyphens() -> None:
    assert as_written("tarot-spil", "tarot-spilin") == "tarot-spil"
    assert as_written("tækni-vandræði", "tæknivandræðum") == "tæknivandræði"
    assert find_entry("tarot-spil", "hk", "tarot-spilin", "ÞFFTgr")[1] == "tarot-"
    assert find_entry("tækni-vandræði", "hk", "tæknivandræðum", "ÞGFFT")[1] == "tækni"


@pytest.mark.parametrize(
    "path",
    ["/frett/" + NO_ARTICLE, "/frett/x", "/ord/x/hestur", "/wp-login.php", "/um/x"],
)
def test_missing_pages(client: Any, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    # Still the application, which explains it to people
    assert "Greynir" in response.text


@pytest.mark.parametrize(
    "path", ["/api/x", "/api/articles/" + NO_ARTICLE, "/api/words/x/hestur"]
)
def test_missing_data(client: Any, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    assert response.json == {"error": "Not Found"}


def test_all_pages_are_known(client: Any) -> None:
    """The server must know all the addresses that the application has"""
    with open(ROUTES_TS, encoding="utf-8") as f:
        source = f.read()
    slugs = dict(re.findall(r"(person|place|entity): '(\w+)'", source))
    paths = re.findall(r"^  \w+: ['`](/.*)['`],$", source, flags=re.M)
    assert len(slugs) == 3 and len(paths) >= 10
    for path in paths:
        for kind, slug in slugs.items():
            path = path.replace("${NAME_SLUGS.%s}" % kind, slug)
        if ":id" in path:
            continue  # Depends on the article
        path = path.replace(":category", "kk").replace("*", "hestur")
        assert client.get(path).status_code == 200, path


def test_returning_visitors_get_the_page_again(client: Any) -> None:
    etag = client.get("/").headers["ETag"]
    assert client.get("/", headers={"If-None-Match": etag}).status_code == 304
    response = client.get("/x", headers={"If-None-Match": etag})
    assert response.status_code == 404 and response.data
