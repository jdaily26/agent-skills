#!/usr/bin/env bash
# Install the Kalshi weather bot into ~/.kalshi (or $KALSHI_HOME).
# Safe to re-run: it never overwrites an existing config.json, database,
# or private key.
set -euo pipefail

KALSHI_HOME="${KALSHI_HOME:-$HOME/.kalshi}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Installing into $KALSHI_HOME"
mkdir -p "$KALSHI_HOME/logs"

for f in auto_trader_v2.py kalshi_real.py sync_outcomes.py postmortem_analyzer.py schema.sql; do
  cp "$SCRIPT_DIR/$f" "$KALSHI_HOME/$f"
  echo "  copied $f"
done

if [ ! -f "$KALSHI_HOME/config.json" ]; then
  cp "$(dirname "$SCRIPT_DIR")/config.example.json" "$KALSHI_HOME/config.json"
  echo "  created config.json from the example template (EDIT IT before running)"
else
  echo "  config.json already exists, left untouched"
fi

if [ ! -d "$KALSHI_HOME/venv" ]; then
  python3 -m venv "$KALSHI_HOME/venv"
fi
"$KALSHI_HOME/venv/bin/pip" install -q -r "$(dirname "$SCRIPT_DIR")/requirements.txt"
echo "  python environment ready"

echo "Edit config.json in $KALSHI_HOME and follow SETUP.md for the first scan."
