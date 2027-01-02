"""

    Greynir: Natural language processing for Icelandic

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


    Tests for summarizer.py and for summarize() in queries/util/openai_gpt.py.

    Neither the database nor the OpenAI API is used: both are replaced, as
    summaries cost money and the test database holds no recent articles.

"""

from typing import Any, Dict, List, Optional

import json
import os
import sys
from types import SimpleNamespace

import openai
import pytest

# Shenanigans to enable Pytest to discover modules in the
# main workspace directory (the parent of /tests)
basepath, _ = os.path.split(os.path.realpath(__file__))
mainpath = os.path.join(basepath, "..")
if mainpath not in sys.path:
    sys.path.insert(0, mainpath)

import summarizer  # noqa: E402
from queries.util import openai_gpt  # noqa: E402
from summarizer import Job  # noqa: E402


class FakeClient:
    """Stands in for the OpenAI client and records the requests it gets"""

    def __init__(self, content: Optional[str]) -> None:
        self.content = content
        self.requests: List[Dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs: Any) -> Any:
        self.requests.append(kwargs)
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def use_client(monkeypatch: pytest.MonkeyPatch, content: Optional[str]) -> FakeClient:
    client = FakeClient(content)
    monkeypatch.setattr(openai_gpt, "_client", client)
    return client


def test_summarize_request(monkeypatch: pytest.MonkeyPatch) -> None:
    client = use_client(monkeypatch, '{"is_IS": " Ágrip. ", "pl_PL": "Skrót."}')
    # An iterator can only be read once
    result = openai_gpt.summarize("Texti fréttar", iter(("is_IS", "pl_PL")))
    assert result == {"is_IS": "Ágrip.", "pl_PL": "Skrót."}
    (request,) = client.requests
    assert request["model"] == openai_gpt.SUMMARY_MODEL
    # Newer models reject max_tokens, and a temperature along with reasoning
    assert "max_tokens" not in request
    assert request["reasoning_effort"] == "none"
    assert "Texti fréttar" in request["messages"][-1]["content"]
    schema = request["response_format"]["json_schema"]["schema"]
    assert schema["required"] == ["is_IS", "pl_PL"]
    assert list(schema["properties"]) == ["is_IS", "pl_PL"]


@pytest.mark.parametrize(
    "content",
    [
        None,  # The model refused
        "",
        '{"is_IS": "Ágrip sem var klippt í su',  # Cut short
        '["Ágrip"]',
        json.dumps({"is_IS": "  ", "de_DE": "Zusammenfassung"}),
    ],
)
def test_summarize_unusable(
    monkeypatch: pytest.MonkeyPatch, content: Optional[str]
) -> None:
    use_client(monkeypatch, content)
    assert openai_gpt.summarize("Texti", ["is_IS"]) == {}


def make_jobs(n: int) -> List[Job]:
    return [Job(str(i), f"Frétt {i}", ["is_IS"]) for i in range(n)]


@pytest.fixture
def stored(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """Replaces the database. Returns the list of articles that were stored."""
    ids: List[str] = []
    monkeypatch.setattr(summarizer, "article_text", lambda article_id: article_id)

    def store(job: Job, text: str, summaries: Dict[str, str]) -> bool:
        ids.append(job.article_id)
        return True

    monkeypatch.setattr(summarizer, "store", store)
    return ids


def test_run_stores_each_article(
    monkeypatch: pytest.MonkeyPatch, stored: List[str]
) -> None:
    # Article 2 gets no summary, which affects no other article
    monkeypatch.setattr(
        summarizer, "summarize", lambda text, _: {} if text == "2" else {"is_IS": text}
    )
    n = summarizer.WORKERS * 2 + 1
    assert summarizer.run_jobs(make_jobs(n)) == (n - 1, True)
    assert stored == [str(i) for i in range(n) if i != 2]


def test_dry_run_stores_nothing(
    monkeypatch: pytest.MonkeyPatch, stored: List[str]
) -> None:
    monkeypatch.setattr(summarizer, "summarize", lambda text, _: {"is_IS": text})
    assert summarizer.run_jobs(make_jobs(3), dry_run=True) == (3, True)
    assert stored == []


def test_run_stops_when_api_fails(
    monkeypatch: pytest.MonkeyPatch, stored: List[str]
) -> None:
    calls: List[str] = []

    def fail(text: str, _: List[str]) -> Dict[str, str]:
        calls.append(text)
        raise openai.OpenAIError("Out of funds")

    monkeypatch.setattr(summarizer, "summarize", fail)
    assert summarizer.run_jobs(make_jobs(50)) == (0, False)
    assert len(calls) == summarizer.WORKERS
    assert stored == []


def test_missing_key(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(summarizer, "OPENAI_KEY_PRESENT", False)
    assert summarizer.summarize_articles(10, 10, 2) == 1
    assert "OPENAI_API_KEY" in capsys.readouterr().err
