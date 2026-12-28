"""

    Greynir: Natural language processing for Icelandic

    UI prototype ("ui-next")

    A stand-alone, clickable proposal for a new greynir.is front end, using
    real articles. It is deliberately separate from main.py and routes/, so that
    the two can be compared side by side.

    Serves the JSON API in backend/ and the React application in web/, which must
    have been built first (see README.md). Run from the repository root:

        .venv/bin/python ui_next/server.py [port]

"""

from __future__ import annotations

from typing import Any

import os
import sys

from backend.api import api  # Must come first: it prepares the environment

from flask import Flask, Response, send_from_directory

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "dist")

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False  # type: ignore
app.json.sort_keys = False  # type: ignore
app.register_blueprint(api)


@app.get("/assets/<path:fname>")
def assets(fname: str) -> Response:
    # The build puts a hash of the contents in these names, so they never change
    return send_from_directory(os.path.join(DIST, "assets"), fname, max_age=31536000)


@app.get("/favicon.svg")
def favicon() -> Response:
    return send_from_directory(DIST, "favicon.svg")


@app.get("/")
@app.get("/<path:_path>")
def index(_path: str = "") -> Any:
    """Every other address belongs to a page that the application draws itself"""
    return send_from_directory(DIST, "index.html", max_age=0)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5577
    # Loopback only: view it through an SSH tunnel
    app.run(host="127.0.0.1", port=port, threaded=True, debug=False)
