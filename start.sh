#!/usr/bin/env bash
# Render runs this as the web service's Start Command, every time the
# service (re)starts - including waking back up from being asleep, which is
# effectively "when someone opens the link" on the free plan.
#
# Before serving the app, it:
#   1. Re-downloads today's GPU prices from Lambda Cloud.
#   2. Rebuilds database.duckdb from the CSV files in db/data/ (including
#      whatever gpu_price.csv step 1 just wrote).
#   3. Starts the app itself.
#
# "set -e" stops the script immediately if any line fails, EXCEPT the
# download step below, which is wrapped in its own if/else so a failed
# download never stops the app - it just keeps the last GPU prices that
# were already saved in db/data/gpu_price.csv instead of making any up.
set -e

if uv run python db/make_gpu_prices.py; then
    echo "Refreshed GPU prices from Lambda Cloud."
else
    echo "WARNING: could not refresh GPU prices from Lambda Cloud this time; using the last saved prices in db/data/gpu_price.csv instead."
fi

uv run python db/build.py

exec uv run marimo run app.py --host 0.0.0.0 --port "$PORT" --headless
