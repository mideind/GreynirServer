#!/usr/bin/env bash
#
# This is run once every morning by cron.
#
# It does two things: re-parses a batch of the articles whose parser_version
# is older than the current one, then re-processes whatever has been re-parsed.
#

set -o errexit   # Exit when a command fails
# set -o nounset   # Disallow unset variables
set -o pipefail  # Pipeline command fails if any command fails

# Repository root, derived from this script's own location. Previously this was
# ~/Greynir, which resolved only through the greynir account's
# ~/Greynir -> github/Greynir symlink. pwd -P resolves that symlink, so SRC is
# always the real path (~/github/Greynir) no matter how the script is invoked,
# and the script keeps working if the checkout is renamed.
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

cd "$SRC" || exit 1
# shellcheck disable=SC1091
source venv/bin/activate

# Number of articles to re-parse, and then re-process, per night
REPARSE_LIMIT=20000

# ---------------------------------------------------------------------------
# RE-PARSE. Re-enabled 2026-12-08, having been switched off since 2026-08-03.
#
# `--reparse` selects articles whose parser_version is older than the current
# one, oldest parse first (scraper.py, iter_unparsed_articles). The version
# string starts with the time stamp of the installed grammar file, so EVERY
# build of the pipeline venv counts as a new version and puts the entire
# archive (~1.5M articles) back in the queue. At 20,000 a night one pass takes
# about eleven weeks; with GreynirEngine released more often than that, this
# is a rolling refresh of the archive and never finishes. That is intended.
#
# Why it was switched off: `--reparse` does not just parse again. It extracts
# the text afresh from the STORED HTML with the CURRENT scrape helper. A sweep
# started on 2025-05-16 ran every pre-2023 ruv.is article through a helper
# that, after RÚV's move to Next.js, could no longer find the body in their
# old Drupal markup. It overwrote 181,712 articles with an empty body, empty
# tokens and no tree, and nothing noticed for ten months. See PLAN.md 1.4.
#
# What makes it safe to run now:
#
# 1. The reparse guard in Article.parse() refuses to store a result that has
#    no parsed sentences, or less than half the stored number of sentences,
#    where the article had a parse. The row is left as it was and the refusal
#    is recorded in the reparse_refusals table, which is the work list for
#    helpers that need fixing. Refused articles are skipped until the next
#    parser version.
# 2. A dry run on 2026-12-08 re-extracted and parsed 16,686 articles, up to
#    100 per root and year, without storing anything. The text came out the
#    same as what is stored for every root and year, with two exceptions that
#    are both correct: ministry pages from 2017-2019 that are menus and not
#    articles (they yield nothing now and are refused, which keeps their
#    stored junk until it is cleared out), and mbl.is articles that lose the
#    subscription box. Of the sentences that are the same, 86.8% had a parse
#    and 88.9% get one with GreynirEngine 4.4.0.
# 3. Roots whose scrape helper cannot be loaded are left out of the selection
#    (reykjanes.local), so they do not sit at the head of the queue.
#
# The guard does not catch a helper that loses a third of an article, or one
# that adds text. A sample of 100 per root and year would not show a page
# layout that is rare within its year either. After changing a scrape helper,
# check it against stored HTML of every era of that root before the next run.
#
# Four processes, not all eight cores: the half-hourly scraper and the web
# server run at the same time.
# ---------------------------------------------------------------------------

GREYNIR_DB_HOST="greynir.is" timeout 150m python scraper.py --reparse \
    --limit=$REPARSE_LIMIT --numprocs=4 \
    || echo "!!! scraper.py --reparse exited $? (124 = killed by timeout) -- continuing"

# RE-PROCESS. processor.py --update selects articles where processed < parsed,
# so it is what gives entities, persons and locations to anything re-parsed,
# above or by hand. Without it those articles have new trees but old
# extractions. The limit must be no lower than that of the re-parse stage.
#
# A stage killed by its timeout (exit 124) must not abort the run: errexit is
# on, so that would silently skip every later stage. See the equivalent note in
# runscraper.sh.

GREYNIR_DB_HOST="greynir.is" timeout 120m python processor.py --update --limit=$REPARSE_LIMIT \
    || echo "!!! processor.py --update exited $? (124 = killed by timeout) -- continuing"

deactivate
