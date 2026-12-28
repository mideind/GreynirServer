"""Database access, caching and small helpers shared by the API's modules"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

import re
import time
from datetime import datetime, timezone
from functools import wraps

from iceaddr.db import shared_db as iceaddr_db
from islenska import Bin
from sqlalchemy import text as sql_text

from db import SessionContext

BIN = Bin()

# Towns and districts, with coordinates. processors/locations.py only stores names
# that BÍN files under countries, streets, natural features and cities, so towns
# (BÍN's "þor" class: Akureyri, Reykjavík, Selfoss...) never reach the locations
# table. We find them through the words table instead.
TOWNS: Dict[str, Tuple[float, float]] = {
    r["nafn"]: (r["lat_wgs84"], r["long_wgs84"])
    for r in iceaddr_db.connection().execute(
        "select nafn, lat_wgs84, long_wgs84 from ornefni where flokkur='Þéttbýli'"
    )
}


def cached(seconds: int) -> Callable[..., Any]:
    """Small in-process TTL cache, sufficient for a prototype"""

    def deco(f: Callable[..., Any]) -> Callable[..., Any]:
        store: Dict[Any, Tuple[float, Any]] = {}

        @wraps(f)
        def inner(*args: Any) -> Any:
            now = time.time()
            hit = store.get(args)
            if hit and hit[0] > now:
                return hit[1]
            val = f(*args)
            if len(store) > 300:
                store.clear()
            store[args] = (now + seconds, val)
            return val

        return inner

    return deco


def rows(q: str, /, **kw: Any) -> List[Any]:
    with SessionContext(read_only=True) as session:
        if "timeout" in kw:
            session.execute(
                sql_text("set local statement_timeout = {0}".format(int(kw.pop("timeout"))))
            )
        return session.execute(sql_text(q), kw).fetchall()


def clean(s: Optional[str]) -> str:
    """Remove soft hyphens, which some sources sprinkle over their headings"""
    return re.sub(r"\s+", " ", (s or "").replace("\xad", "")).strip()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(ts: datetime) -> str:
    """Timestamps are stored in UTC, without saying so. Say so to the client."""
    return ts.isoformat(timespec="seconds") + "Z"
