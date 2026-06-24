#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUT_LOG="$SCRIPT_DIR/dashboard.out.log"
ERR_LOG="$SCRIPT_DIR/dashboard.err.log"

echo "== dashboard.out.log =="
tail -n 80 "$OUT_LOG" 2>/dev/null || echo "no stdout log yet"

echo
 echo "== dashboard.err.log =="
tail -n 80 "$ERR_LOG" 2>/dev/null || echo "no stderr log yet"
