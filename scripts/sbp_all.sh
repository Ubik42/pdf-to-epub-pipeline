#!/usr/bin/env bash
# SBP regression over every task in jobs/*.toml (see scripts/sbp_regress.py).
# Usage: bash scripts/sbp_all.sh [build]
cd "$(dirname "$0")/.."
if [ "${1:-}" = "build" ]; then shift; exec python scripts/sbp_regress.py --build "$@"; fi
exec python scripts/sbp_regress.py "$@"
