#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    echo "Fish Bot is not installed yet. Run ./install.sh first." >&2
    exit 1
fi
exec .venv/bin/python fish_bot.py "$@"
