"""

    Greynir: Natural language processing for Icelandic

    OpenAI GPT interface module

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


    This module provides an interface to OpenAI's GPT language models.

"""

from typing import (
    Any,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Tuple,
    TypedDict,
)

import re
import os
import json

import openai
from openai.types.chat import ChatCompletion, ChatCompletionMessageParam

from settings import Settings


class HistoryDict(TypedDict):
    """A single history item"""

    q: str
    a: str


# The list of previous Q/A pairs
HistoryList = List[HistoryDict]

# Set the OpenAI API key
api_key = os.getenv("OPENAI_API_KEY") or ""

OPENAI_KEY_PRESENT = bool(api_key)
DEFAUL_MODEL = "gpt-3.5-turbo"

# GPT model to use
MODEL = os.getenv("OPENAI_MODEL") or DEFAUL_MODEL

# GPT model that writes article summaries. It is set apart from MODEL, since
# a much cheaper model does this job well, which matters when every article
# gets a summary (see summarizer.py). summarize() turns reasoning off, so the
# model must allow that.
SUMMARY_MODEL = os.getenv("OPENAI_SUMMARY_MODEL") or "gpt-6-luna"

# A limit on the length of a response with all its summaries. The summaries of
# an article are typically 400 tokens in total, but a response that hits the
# limit is cut short and therefore useless, so leave ample room.
SUMMARY_MAX_TOKENS = 4000

LANG_MACRO = "$LANG="
LANG_REGEX = re.compile(r"\$LANG=([a-z]{2}_[A-Z]{2})\$(.*)", re.DOTALL)

# Global OpenAI client, constructed on first use.
#
# Constructing it at import time breaks every import of this module when no key
# is configured: openai 1.x accepted a falsy api_key and only failed on the
# request itself, but 2.x raises OpenAIError from the constructor. routes/api.py
# imports us at startup, so an eager client took the whole app down with it.
_client: Optional[openai.Client] = None


def _get_client() -> openai.Client:
    """Return the shared OpenAI client, creating it on first use."""
    global _client
    if _client is None:
        _client = openai.Client(api_key=api_key)
    return _client


def jdump(s: Any) -> str:
    """Dump a JSON-serializable object to a string"""
    return json.dumps(s, ensure_ascii=False)


class Completion:
    """Generates OpenAI completions"""

    @classmethod
    def _create(cls, *args: Any, **kwargs: Any) -> ChatCompletion:
        """
        Creates a new completion while handling formatting and parsing.
        Newer OpenAI models require max_completion_tokens instead of
        max_tokens. We send max_tokens (compatible with the installed
        openai library) but catch API rejection and construct a raw
        request with max_completion_tokens if needed.
        """
        if "max_tokens" in kwargs:
            max_val = kwargs.pop("max_tokens")
            try:
                return _get_client().chat.completions.create(
                    *args, model=MODEL, max_tokens=max_val, **kwargs
                )
            except openai.BadRequestError as e:
                if "max_completion_tokens" in str(e):
                    # Model requires the new parameter name
                    return _get_client().chat.completions.create(
                        *args,
                        model=MODEL,
                        extra_body={"max_completion_tokens": max_val},
                        **kwargs,
                    )
                raise
        return _get_client().chat.completions.create(*args, model=MODEL, **kwargs)

    @classmethod
    def create_from_preamble_and_history(
        cls,
        *,
        system: str,
        preamble: str = "",
        history_list: HistoryList = [],
        query: str,
        **kwargs: Any,
    ) -> ChatCompletion:
        """Assemble a prompt for the GPT model given a preamble and history"""
        messages: List[ChatCompletionMessageParam] = []
        messages.append({"role": "system", "content": system})
        for h in history_list:
            if "q" in h and "a" in h:
                # Put the preamble in front of the first user query
                user = preamble + "\n" + h["q"] if preamble else h["q"]
                preamble = ""
                messages.append({"role": "user", "content": user})
                messages.append({"role": "assistant", "content": h["a"]})
        # Put the preamble in front of the query, if not already included
        query = preamble + "\n" + query if preamble else query
        messages.append({"role": "user", "content": query})
        if Settings.DEBUG:
            print(json.dumps(messages, ensure_ascii=False, indent=2))
        return cls._create(messages=messages, **kwargs)


def detect_language(answer: str) -> Tuple[str, str]:
    # Use regex to extract language code from $LANG=...$ prefix, if present
    if not answer:
        return "", ""
    locale = ""
    m = re.match(LANG_REGEX, answer)
    if m:
        # A language code is specified:
        # set the voice synthesizer locale accordingly
        answer = m.group(2).strip()
        locale = m.group(1)
    # Delete additional (spurious) $LANG=...$ prefixes and any text that follows
    ix = answer.find(LANG_MACRO)
    if ix >= 0:
        answer = answer[0:ix].strip()
    return locale, answer


LANGUAGE_NAMES: Mapping[str, str] = {
    "is_IS": "Icelandic",
    "en_US": "English",
    "pl_PL": "Polish",
}


def summarize(text: str, languages: Iterable[str]) -> Dict[str, str]:
    """Summarize the given text in the given languages using a GPT model.
    Languages that the model returns no summary for are left out."""
    languages = list(languages)
    if Settings.DEBUG:
        print(f"Summarizing text using model {SUMMARY_MODEL}")

    # Compose a one-shot guidance prompt for GPT
    examples = ", ".join(
        f'"{lang}": "{{{LANGUAGE_NAMES.get(lang, lang)} summary}}"'
        for lang in languages
    )
    query = (
        f"The following text is a news article that is probably in Icelandic:\n\n"
        f"---\n\n{text}\n\n---\n\n"
        "Summarize the article in each of the languages indicated, "
        "in 3 sentences or less for each language. "
        "Output the summaries in JSON, formatted like so:"
        f"\n\n{{ {examples} }}\n\n"
    )
    # This doesn't go through Completion, which is tied to MODEL
    response = _get_client().chat.completions.create(
        model=SUMMARY_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are an expert at summarizing text "
                "in multiple languages.",
            },
            {"role": "user", "content": query},
        ],
        max_completion_tokens=SUMMARY_MAX_TOKENS,
        # A call takes 3-4 seconds. The default timeout is ten minutes.
        timeout=60.0,
        # Reasoning adds nothing to summaries, and with it the model
        # accepts no temperature but the default
        reasoning_effort="none",
        temperature=0.0,
        # Have the API guarantee exactly one string for each language
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "summaries",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {lang: {"type": "string"} for lang in languages},
                    "required": languages,
                    "additionalProperties": False,
                },
            },
        },
    )
    try:
        content = response.choices[0].message.content
        if Settings.DEBUG:
            print(f"Summarization result: {content}")
        summaries = json.loads(content or "{}")
        return {
            lang: summary.strip()
            for lang in languages
            if (summary := summaries.get(lang)) and summary.strip()
        }
    except Exception:
        return dict()  # No usable answer from GPT model: No summary available
