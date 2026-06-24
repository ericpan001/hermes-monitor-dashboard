#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -f "$SCRIPT_DIR/.env.dashboard" ]]; then
  set -a
  source "$SCRIPT_DIR/.env.dashboard"
  set +a
fi
LABEL="${DASHBOARD_LAUNCHD_LABEL:-com.example.hermes-monitor-dashboard}"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_NOW=$(id -u)
BASE_URL="${DASHBOARD_PUBLIC_BASE_URL:-https://dash.example.com}"

echo "== restarting dashboard =="
launchctl bootout gui/${UID_NOW} "$PLIST" 2>/dev/null || true
launchctl bootstrap gui/${UID_NOW} "$PLIST"
sleep 2
launchctl print gui/${UID_NOW}/${LABEL} | sed -n '1,70p'

echo
printf "== local health ==\n"
curl -sS -i http://127.0.0.1:8765/health | sed -n '1,8p'

echo
printf "== public health ==\n"
curl -sS -i "${BASE_URL}/health" | sed -n '1,8p'
