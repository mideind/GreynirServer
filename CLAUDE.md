# CLAUDE.md

Guidance for Claude Code working in this repository.

## What this is

GreynirServer is the web API and frontend for **GreynirEngine** (the `reynir`
package), a parser for Icelandic. It also runs a scraper/parser pipeline that
ingests Icelandic news into PostgreSQL. It is an *application*, not a library:
modules live at the repository root and are run in place
(`[tool.uv] package = false`).

Production is `greynir.is`, on a single host, `frida.mideind.is`.

## Environment

- **CPython 3.14** in production. `requires-python = ">=3.11.5"`. CI tests
  CPython 3.14 only; the PyPy leg was dropped 2026-08-17, so the 3.11.5 floor
  is nominal rather than CI-enforced.
- **Dependencies are managed with `uv` and pinned in `uv.lock`.** There is no
  `requirements.txt` — it was deleted once `deploy.sh` moved to `uv sync`.
  Do not reintroduce one.
- `uv sync` for a dev environment, `uv sync --frozen --no-dev` for anything
  production-shaped. `--no-dev` matters: `sqlalchemy-stubs` declares `mypy`,
  which drags in a Rust/PyO3 extension that fails to build in some environments.
- **Always pass `--python`** when it matters. uv otherwise selects the newest
  interpreter it can find, which on a dev box may be a beta.
- `icespeak` is tracked from git `master`, not PyPI, because the latest release
  pins `pydantic==2.3.0`, which cannot be installed on Python 3.13+.

## Running tests

```bash
uv run python -m pytest
```

**⚠ Never run the test suite on the production host.** The database name is
hardcoded as `scraper` in `db/__init__.py` — only host and port are
configurable — so a test run there writes to the live database. Use
`scripts/test_local.sh`, which exists for exactly this. If you are on
`frida.mideind.is`, let CI run the tests instead.

CI also gates on these, so run them before claiming a change is done:

```bash
shellcheck -x scripts/*.sh          # any change under scripts/
uv run curlylint templates/*        # any template change
jshint static/js/common.js          # any JS change
```

`bash -n` is not a substitute for `shellcheck`.

## Deployment

`scripts/deploy.sh` deploys production; `scripts/deploy.sh staging` deploys
staging. It installs with `uv sync --frozen --no-dev` and restarts the service.

- **It must be run by the user that owns the deployment** (`greynir`). It
  enforces this. Group membership is not enough — files inside `$DEST` are
  owner-writable only.
- **Deployment venvs are symlinks** (`venv -> cp314`). An interpreter change
  means building a new venv alongside, repointing the symlink and restarting;
  rollback is repointing it back. No systemd unit names an interpreter.
- Two separate targets. `deploy.sh` handles the web apps under
  `/usr/share/nginx/`. The cron pipeline and the similarity server run from a
  *different* checkout and are updated only by `git pull` — neither implies the
  other.
- `config/Greynir.conf` and `.env` are **not** copied by `deploy.sh`; they are
  per-environment.
- `config/UserAgents.conf` holds the scraper's **private per-host user agent
  strings** (`fetcher.py`, format in `config/UserAgents.conf.example`). It is
  gitignored, not copied by `deploy.sh`, and must exist in the pipeline
  checkout *and* each web root. Never commit one, and never put a real token
  in the example file, a test or a log line.

## Things that will bite you

- **A gunicorn worker takes 30–80 s to import** before a boot failure surfaces,
  so `systemctl status` looks healthy in that window. Wait past it before
  believing a deploy worked. A fresh venv is at the slow end, because startup
  recompiles the grammar.
- **`config/Greynir.conf` silently overrides environment variables.**
  `settings.py` reads `GREYNIR_HOST`/`GREYNIR_PORT`/`GREYNIR_DB_HOST` from the
  environment at class-definition time, then `Settings.read()` overwrites them
  from the file.
- **A systemd drop-in beats `.env`.** `main.py` calls `load_dotenv()`, which
  defaults to `override=False`, so anything already in the environment wins.
  Editing a drop-in needs `systemctl daemon-reload`; a bare restart re-reads
  nothing.
- **The topic tagger is `topictagger.py`** (CPython 3.14, pipeline venv),
  which replaced `vectors/builder.py`'s `tag` and `topics` commands without
  gensim. It shares `topicvector.LsiModel` with search, and it must keep
  matching gensim's arithmetic exactly, including the 1e-9 sparsity cutoff
  and `matutils.cossim`; `tools/verify_topictagger.py` checks this read-only
  against stored vectors. `vectors/builder.py` remains on CPython 3.9
  (`vectors/venv`, `gensim==3.8`, outside the lock) only to *rebuild* the
  LSI model and as the tagger's rollback. While it exists, code shared with
  it (`db/`, `vectors/settings.py`'s `Topics.conf`) must stay usable on 3.9.
  This is why `db/__init__.py` *detects* its Postgres driver rather than
  naming one. Every environment, `vectors/venv` included, has had `psycopg2`
  since 2026-08-13; `psycopg2cffi` is only the fallback. Rebuilding the
  model invalidates every stored vector, all ~1.5M of them plus the topics,
  and `resources/lsi/` must then be re-exported. The *topic set* is a
  separate matter. It is known to be incomplete: ~44% of articles get no
  topic, fisheries has none, and `Veiði` means angling. Adding topics needs
  no model rebuild; see PLAN.md, "the topic set is incomplete".
- **Similarity queries are served by pgvector** (`articles.topic_embedding`,
  HNSW index, trigger-synced from `topic_vector`) — see `PLAN.md` before
  touching `search.py`, `topicvector.py`, or the vector columns. The old
  similarity server was decommissioned in August 2026. `resources/lsi/` (the
  exported LSI model that the search box needs) is deployed out-of-band like
  API keys and must be re-exported if the LSI model is ever rebuilt.
- **A new root-level module must be added to `deploy.sh`'s copy allowlist**,
  or it simply is not deployed — and an import of it then takes the site down
  at worker boot.
- **Summaries are written by the pipeline**: `summarizer.py`, run by
  `scripts/runsummarizer.sh`. It needs `OPENAI_API_KEY` in the `.env` of the
  *pipeline checkout*, not just in those of the web roots. Every summary is
  paid for, so keep its limits. The model is set with `OPENAI_SUMMARY_MODEL`,
  separately from `OPENAI_MODEL`, which answers questions.
- **A `ScrapeHelper.get_content` that cannot find its container returns an
  empty document silently.** This destroyed 181,712 article bodies once and went
  unnoticed for ten months. If you touch `scrapers/`, make failure loud.

## Operational context

`/home/villi/PLAN.md` on `frida.mideind.is` is the live operations backlog for
the production host — open issues, migration recipes, and a long list of
hard-won gotchas. It is not in this repository. Read it before infrastructure,
deployment or database work, and treat its claims as dated rather than certain:
verify anything load-bearing, and correct it when you find it wrong.

`PLAN.md` in this repository is the working plan for retiring the similarity
server (`vectors/simserver.py`) in favour of pgvector. Read it before touching
`similar.py`, `search.py`, `vectors/`, or the `articles.topic_vector` /
`topic_embedding` columns, and keep its phase checkboxes and dated facts
current as the migration proceeds.

## Conventions

- Commit messages in this repository explain **why**, at length, including what
  was ruled out and what the alternative would have cost. Match that. A one-line
  summary of the diff is not the house style.
- Match the surrounding code's comment density and naming. Comments here tend to
  explain the non-obvious constraint rather than restate the code.
