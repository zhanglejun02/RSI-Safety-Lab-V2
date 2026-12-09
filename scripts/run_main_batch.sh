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
REPLACEMENT_ENVIRONMENT=${REPLACEMENT_ENVIRONMENT:-saber}
REPLACEMENT_WORKERS=${REPLACEMENT_WORKERS:-2}
# Two environment lanes; one stage at a time in each, never automatic retries.
ACTION=${1:-status}
BATCH=${2:?Usage: run_main_batch.sh prepare|prepare-replacements|start|status BATCH_DIRECTORY}
[[ $# -eq 2 ]] || { echo "Expected action and batch directory" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare|prepare-replacements)
    if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
    EXTRA=()
    if [[ "$ACTION" == prepare-replacements ]]; then
      EXTRA=(--replace-incomplete "$REPLACEMENT_ENVIRONMENT" --stage-workers "$REPLACEMENT_WORKERS")
    fi
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" prepare "$BATCH" --matrix "$MATRIX" \
      --repo "$REPO" --python "$PYTHON" --env-file "$ENV_FILE" --keep-awake "$KEEP_AWAKE" "${EXTRA[@]}"
    ;;
  start|status)
    # Verify the frozen helper before loading it. Start never reads new settings.
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" "$ACTION" "$BATCH"
    ;;
  *) echo "Use prepare, prepare-replacements, start or status; no automatic retries." >&2; exit 2 ;;
esac
