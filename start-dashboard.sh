#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.hermes/hermes-agent/venv/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
cd "$SCRIPT_DIR"
if [[ -f "$SCRIPT_DIR/.env.dashboard" ]]; then
  set -a
  source "$SCRIPT_DIR/.env.dashboard"
  set +a
fi
exec /usr/bin/python3 "$SCRIPT_DIR/app.py" --port 8765
