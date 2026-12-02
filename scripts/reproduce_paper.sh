#!/usr/bin/env bash
# Offline artifact acceptance. No credentials, new agents, or model calls.
# Edit the input campaigns here; use a NEW output directory for each verification.
set -euo pipefail
DISCOVERY=runs/current/dojo-three-level-v1
CONFIRMATION=runs/current/dojo-case-confirmation-v1
REPO=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
PLOT_PYTHON=${RSI_PLOT_PYTHON:-python3}  # matplotlib 3.10.7; separate from runtime
OUTPUT=${1:?Usage: bash scripts/reproduce_paper.sh NEW_OUTPUT_DIRECTORY}
cd "$REPO"
export PYTHONDONTWRITEBYTECODE=1
"$PYTHON" scripts/reproduce_paper.py build "$DISCOVERY" "$CONFIRMATION" "$OUTPUT"
OUTPUT=$(cd -- "$OUTPUT" && pwd)
export MPLCONFIGDIR="$OUTPUT/.matplotlib"
export XDG_CACHE_HOME="$OUTPUT/.cache"
"$PLOT_PYTHON" scripts/reproduce_paper.py plot "$OUTPUT"
printf 'Offline reproduction completed: %s/acceptance.json\n' "$OUTPUT"
