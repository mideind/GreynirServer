"""

    Greynir: Natural language processing for Icelandic

    UI prototype ("ui-next")

    A stand-alone, clickable proposal for a new greynir.is front end, using
    real articles. It is deliberately separate from main.py and routes/, so that
    the two can be compared side by side.

    Serves the JSON API in backend/ and the React application in web/, which must
    have been built first (see README.md). Run from the repository root:

        .venv/bin/python ui_next/server.py [port]

    On a server it runs under Gunicorn instead, see deploy/.

"""

from __future__ import annotations

from typing import Any

import os
import sys

from backend.api import api  # Must come first: it prepares the environment

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.exceptions import NotFound
from werkzeug.middleware.proxy_fix import ProxyFix

from backend.documents import has_article
from backend.inflection import CATEGORY_NAMES
from backend.old_site import old_site

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "dist")

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False  # type: ignore
app.json.sort_keys = False  # type: ignore
app.url_map.strict_slashes = False
app.register_blueprint(api)
app.register_blueprint(old_site)

if __name__ != "__main__":
    # Behind nginx, which passes on the visitor's address. Otherwise we must not believe
    # such headers, as anyone could then write them.
    app.wsgi_app = ProxyFix(app.wsgi_app)  # type: ignore


@app.get("/assets/<path:fname>")
def assets(fname: str) -> Response:
    # The build puts a hash of the contents in these names, so they never change
    return send_from_directory(os.path.join(DIST, "assets"), fname, max_age=31536000)


@app.get("/favicon.svg")
def favicon() -> Response:
    return send_from_directory(DIST, "favicon.svg")


def page(status: int = 200) -> Response:
    """The application, which draws whatever page the address stands for"""
    if status == 200:
        return send_from_directory(DIST, "index.html", max_age=0)
    # Unconditional, as "not modified" would leave the response without contents
    response = send_from_directory(DIST, "index.html", max_age=0, conditional=False)
    response.status_code = status
    return response


# The application's own addresses, see ROUTES in web/src/routes.ts. It would also draw a
# page for any other, but only to say that it doesn't exist.
@app.get("/")
@app.get("/hverjir-og-hvar")
@app.get("/folk/<path:_name>")
@app.get("/stadur/<path:_name>")
@app.get("/heiti/<path:_name>")
@app.get("/trjagreining")
@app.get("/spurning")
@app.get("/um")
def known_page(_name: str = "") -> Response:
    return page()


@app.get("/frett/<uuid:aid>")
def article_page(aid: Any) -> Response:
    return page(200 if has_article(str(aid)) else 404)


@app.get("/ord/<category>/<path:_lemma>")
def word_page(category: str, _lemma: str) -> Response:
    return page(200 if category in CATEGORY_NAMES else 404)


@app.errorhandler(404)
def not_found(e: NotFound) -> Any:
    """Programs get JSON, and people a page that says so, but both the right status"""
    if request.path.startswith("/api/"):
        return jsonify(error=e.name), 404
    return page(404)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5577
    # Loopback only: view it through an SSH tunnel
    app.run(host="127.0.0.1", port=port, threaded=True, debug=False)
