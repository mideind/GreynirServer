"""

    Greynir: Natural language processing for Icelandic

    Back end of the UI prototype ("ui-next")

    A read-only JSON API over the articles, names and words that Greynir has
    collected, and over its parser. It shares the database models, the tree
    code and the parser with the current site, but none of its routes.

    Importing this package prepares the environment that those shared modules
    expect. It must therefore happen before any of them is imported.

"""

import os
import sys

from dotenv import load_dotenv

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Greynir's modules live in the repository root and read files relative to it
os.chdir(BASE)
if BASE not in sys.path:
    sys.path.insert(0, BASE)

# For the little that we write ourselves. systemd creates a directory for the service
# and names it in this variable (see deploy/).
STATE_DIR = os.environ.get("STATE_DIRECTORY") or os.path.join(BASE, "ui_next", "state")
os.makedirs(STATE_DIR, exist_ok=True)

# This must be set before the first database connection is made. libpq passes
# these options on to the server, which then rejects any INSERT/UPDATE/DELETE/DDL,
# so that the prototype is safe to run next to the production database.
os.environ["PGOPTIONS"] = (
    "-c default_transaction_read_only=on -c statement_timeout=12000"
)

# The key for GPT is kept here. This must also come before the modules that use it.
load_dotenv(os.path.join(BASE, ".env"))

from settings import Settings  # noqa: E402

Settings.read(os.path.join("config", "Greynir.conf"))
