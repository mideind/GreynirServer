"""What the page about Greynir says that changes from time to time"""

from __future__ import annotations

from typing import Any, Dict

import platform

import reynir
import tokenizer

from .common import cached, rows


@cached(3600)
def about() -> Dict[str, Any]:
    articles = rows("select count(*) from articles where tree is not null")[0][0]
    sentences, parsed = rows(
        """select coalesce(sum(num_sentences), 0), coalesce(sum(num_parsed), 0)
        from articles where tree is not null
        and timestamp > now() at time zone 'utc' - interval '30 days'"""
    )[0]
    sources = rows(
        """select coalesce(min(r.description), r.domain), count(*) from roots r
        join articles a on a.root_id=r.id where r.visible
        and a.timestamp > now() at time zone 'utc' - interval '30 days'
        group by r.domain order by 2 desc"""
    )
    return dict(
        articles=articles,
        # The share of recent sentences that the parser could find a tree for
        parsed=parsed / sentences if sentences else None,
        sources=[name for name, _ in sources],
        versions=[
            dict(
                name="GreynirEngine",
                version=reynir.__version__,
                repository="mideind/GreynirEngine",
            ),
            dict(
                name="Tokenizer",
                version=tokenizer.__version__,
                repository="mideind/Tokenizer",
            ),
            dict(
                name="Python",
                version=platform.python_version(),
                repository="python/cpython",
            ),
        ],
    )
