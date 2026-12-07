#!/usr/bin/env bash
# Opt-in, bounded continuation after a running tmux campaign stops on a network error.
# This never resends an unknown request; the original launcher owns saved resume.
set -euo pipefail
BACKOFF_SECONDS=${RSI_RECOVERY_BACKOFF_SECONDS:-60,120,240}
POLL_SECONDS=${RSI_RECOVERY_POLL_SECONDS:-10}
if [[ $# -ne 4 ]]; then
  echo "Usage: bash $0 LAUNCHER CAMPAIGN AFTER_SESSION OUTPUT" >&2
  exit 2
fi
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
cd -- "$REPO"
mkdir -- "$4" # Never replace an earlier supervisor or its receipts.
cp -- "$SCRIPT_DIR/campaign_recovery.py" "$4/supervisor.py"
cp -- "$SCRIPT_DIR/recover_campaign.sh" "$4/recover_campaign.sh"
exec "$PYTHON" -u "$4/supervisor.py" --repo "$REPO" --launcher "$1" \
  --campaign "$2" --after-session "$3" --output "$4" \
  --backoff-seconds "$BACKOFF_SECONDS" --poll-seconds "$POLL_SECONDS"
