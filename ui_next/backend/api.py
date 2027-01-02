"""The HTTP side of the API: reads requests, calls the modules that know the
answers, and returns JSON. The shapes are described in web/src/api/types.ts."""

from __future__ import annotations

from typing import Any

import os

from flask import Blueprint, abort, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from . import BASE, about, documents, feed, inflection, questions, search, subjects, trees
from .common import clean

MAX_ANALYSIS_CHARS = 1200

api = Blueprint("api", __name__, url_prefix="/api")


@api.errorhandler(HTTPException)
def http_error(e: HTTPException) -> Any:
    return jsonify(error=e.name), e.code


@api.get("/feed")
def get_feed() -> Any:
    a = request.args
    before = a.get("before", "")
    try:
        feed.parse_cursor(before)
    except ValueError:
        abort(400)
    return jsonify(
        feed.feed(a.get("topic", ""), a.get("source", ""), a.get("name", "").strip(), before)
    )


@api.get("/feed/filters")
def get_feed_filters() -> Any:
    return jsonify(feed.feed_filters())


@api.get("/trending")
def get_trending() -> Any:
    """Who and where, over the last few days"""
    return jsonify(people=subjects.top_people(2, 10), places=subjects.top_places(3, 24))


@api.get("/overview")
def get_overview() -> Any:
    """Who, where and what, over the last week"""
    return jsonify(
        words=subjects.top_words(30),
        people=subjects.top_people(7, 25),
        places=subjects.top_places(7, 60),
    )


@api.get("/articles/<uuid:aid>")
def get_article(aid: Any) -> Any:
    return jsonify(documents.article(str(aid)) or abort(404))


@api.get("/names/<any(person, place, entity):kind>/<path:name>")
def get_name(kind: str, name: str) -> Any:
    return jsonify(subjects.name_subject(kind, name))


@api.get("/briefs/<any(person, place, entity):kind>/<path:name>")
def get_brief(kind: str, name: str) -> Any:
    return jsonify(subjects.name_brief(kind, name))


@api.get("/words/<category>/<path:lemma>")
def get_word(category: str, lemma: str) -> Any:
    if category not in inflection.CATEGORY_NAMES:
        abort(404)
    return jsonify(
        subjects.word_subject(category, lemma, request.args.get("bin", 0, type=int))
    )


@api.get("/inflections/<category>/<path:lemma>")
def get_inflection(category: str, lemma: str) -> Any:
    a = request.args
    return jsonify(
        inflection.inflection(lemma, category, form=a.get("form", ""), tag=a.get("tag", ""))
    )


@api.get("/search")
def get_search() -> Any:
    return jsonify(search.search(request.args.get("q", "")))


def text_to_parse() -> str:
    txt = str((request.get_json(silent=True) or {}).get("text", "")).strip()
    if not txt or len(txt) > MAX_ANALYSIS_CHARS:
        abort(400)
    return txt


@api.post("/analysis")
def post_analysis() -> Any:
    return jsonify(documents.analyse(text_to_parse()))


@api.post("/trees")
def post_tree() -> Any:
    """The full parse tree of one sentence. A POST, to keep crawlers from the parser."""
    return jsonify(trees.grammar_tree(text_to_parse()))


@api.post("/answers")
def post_answer() -> Any:
    """A POST, since crawlers that follow links must not be able to ask"""
    question = clean(str((request.get_json(silent=True) or {}).get("question", "")))
    question = question.rstrip("?.! ")
    if not question or len(question) > questions.MAX_QUESTION_CHARS:
        abort(400)
    try:
        return jsonify(questions.ask(question, visitor=request.remote_addr or ""))
    except questions.TooManyQuestions:
        abort(429)


@api.get("/about")
def get_about() -> Any:
    return jsonify(about.about())


@api.get("/source-icons/<path:fname>")
def get_source_icon(fname: str) -> Any:
    return send_from_directory(os.path.join(BASE, "static", "img", "sources"), fname)
