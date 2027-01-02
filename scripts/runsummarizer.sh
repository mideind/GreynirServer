#!/usr/bin/env bash
#
# Run article summarization program
#
# summarizer.py has a GPT model write summaries of new articles. It needs
# OPENAI_API_KEY in the .env file of this checkout, and exits 1 without it.
#
# This is a cron job of its own rather than a stage of runscraper.sh, so that
# a slow or failing API can't delay the scraping. Suggested crontab line,
# between two runs of the scraper:
#   25,55 * * * * ~/github/Greynir/scripts/runsummarizer.sh >> ~/github/Greynir/logs/runscraper.log 2>&1

# Repository root, derived from this script's own location. pwd -P resolves
# any symlink, so SRC is always the real path and this survives a rename of
# the checkout.
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

cd "$SRC" || exit 1
# shellcheck disable=SC1091
source venv/bin/activate
# The timeout is shorter than the time between runs, so they never overlap.
# Every article is stored as soon as it is done, so a killed run loses little.
GREYNIR_DB_HOST="greynir.is" timeout 20m python summarizer.py \
    || echo "!!! summarizer.py exited $? (124 = killed by timeout)"
deactivate
