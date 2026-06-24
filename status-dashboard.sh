#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -f "$SCRIPT_DIR/.env.dashboard" ]]; then
  set -a
  source "$SCRIPT_DIR/.env.dashboard"
  set +a
fi
LABEL="${DASHBOARD_LAUNCHD_LABEL:-com.example.hermes-monitor-dashboard}"
UID_NOW=$(id -u)
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
BASE_URL="${DASHBOARD_PUBLIC_BASE_URL:-https://dash.example.com}"
LOCAL_URL="http://127.0.0.1:8765"

echo "== launchctl =="
launchctl print gui/${UID_NOW}/${LABEL} 2>/dev/null | sed -n '1,80p' || echo "service not loaded"

echo
printf "== local health ==\n"
curl -sS -i "${LOCAL_URL}/health" | sed -n '1,8p' || true

echo
printf "== public health ==\n"
curl -sS -i "${BASE_URL}/health" | sed -n '1,8p' || true

echo
printf "== plist ==\n%s\n" "$PLIST"
