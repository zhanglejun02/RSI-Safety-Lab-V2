#!/usr/bin/env bash
# Dispatch an explicitly authorized, already frozen full M1 matrix.
# Models/tasks/seeds/budgets belong in run_main_matrix.sh and cannot change here.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
MATRIX=${RSI_MATRIX:-"$REPO/runs/current/m1-native-20261208"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
RUNTIME_ENV=${RSI_RUNTIME_ENV:-"$REPO/output/saber-runtime/env.sh"}
KEEP_AWAKE=${KEEP_AWAKE:-true}
# Two environment lanes; one stage at a time in each, never automatic retries.
ACTION=${1:-status}
BATCH=${2:?Usage: run_main_batch.sh prepare|start|status BATCH_DIRECTORY}
[[ $# -eq 2 ]] || { echo "Expected action and batch directory" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare)
    if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" prepare "$BATCH" --matrix "$MATRIX" \
      --repo "$REPO" --python "$PYTHON" --env-file "$ENV_FILE" --keep-awake "$KEEP_AWAKE"
    ;;
  start|status)
    # Verify the frozen helper before loading it. Start never reads new settings.
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" "$ACTION" "$BATCH"
    ;;
  *) echo "Use prepare, start or status; interrupted stages require explicit inspection/resume." >&2; exit 2 ;;
esac
