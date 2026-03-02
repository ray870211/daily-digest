#!/bin/bash
set -euo pipefail

WORKSPACE="/Users/ray/develop/openclaw-workspace2"
LOG_DIR="$WORKSPACE/logs"
mkdir -p "$LOG_DIR"

LOG_FILE="$LOG_DIR/digest-$(date +%Y-%m-%d).log"

echo "[$(date)] Starting daily digest..." >> "$LOG_FILE"

cd "$WORKSPACE"
set -a; source "$WORKSPACE/.env"; set +a
uv run daily-digest run >> "$LOG_FILE" 2>&1

echo "[$(date)] Done." >> "$LOG_FILE"
