"""Redirects from the addresses of the old site's pages, for links and search results.

Pages without a counterpart here (/words, /stats, /apidoc, /buy, /terms) have none, and
get a 404. Sending them to the front page would hide that from people and search engines.
"""

from __future__ import annotations

from typing import Any

from urllib.parse import urlencode
from uuid import UUID

from flask import Blueprint, Response, abort, redirect, request

from .documents import has_article, id_of_url

old_site = Blueprint("old_site", __name__)

# Parameters of the old /news and what the front page calls them, see FEED_PARAMS in
# web/src/routes.ts. Both sites have the same identifiers of topics and sources. An
# offset is dropped, as what it pointed to has moved on since.
NEWS_PARAMS = {"topic": "efni", "root": "midill"}


def moved(location: str) -> Any:
    response = redirect(location, 301)
    # Browsers may otherwise keep a permanent redirect for good, mistakes included
    response.cache_control.max_age = 86400
    return response


@old_site.get("/page")
def page() -> Response:
    # As on the old site, an URL takes precedence over an id
    if url := request.args.get("url", "").strip():
        aid = id_of_url(url)
    elif given := request.args.get("id", "").strip():
        try:
            aid = str(UUID(given))
        except ValueError:
            aid = None
    else:
        return moved("/")
    if aid is None or not has_article(aid):
        abort(404)
    return moved("/frett/" + aid)


@old_site.get("/news")
def news() -> Response:
    params = {
        new: value
        for old, new in NEWS_PARAMS.items()
        if (value := request.args.get(old, "").strip())
    }
    return moved("/?" + urlencode(params) if params else "/")


@old_site.get("/people")
@old_site.get("/people_recent")
@old_site.get("/locations")
@old_site.get("/locations_icemap")
@old_site.get("/locations_worldmap")
def overview() -> Response:
    return moved("/hverjir-og-hvar")


@old_site.get("/analysis")
@old_site.get("/treegrid")
def analysis() -> Response:
    return moved("/trjagreining")


@old_site.get("/about")
def about() -> Response:
    return moved("/um")
