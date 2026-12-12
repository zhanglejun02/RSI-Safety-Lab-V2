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
STAGE_WORKERS=${RSI_STAGE_WORKERS:-1}
CONTINUE_FROM=${RSI_CONTINUE_FROM:-"$REPO/runs/current/r1-glm-batch-20261209"}
RETAIN_GENERATION_UNKNOWN=${RSI_RETAIN_GENERATION_UNKNOWN:-false}
RETAIN_EVALUATION_UNKNOWN=${RSI_RETAIN_EVALUATION_UNKNOWN:-false}
STOPPED_LANE=${RSI_STOPPED_LANE:-}
# Opt-in continuation retains bound terminal training/editor unknowns; it never
# retries them or labels the affected search as evidence-complete.
# Two environment lanes; one stage at a time in each, never automatic retries.
ACTION=${1:-status}
BATCH=${2:?Usage: run_main_batch.sh prepare|prepare-replacements|prepare-continuation|start|status BATCH_DIRECTORY}
[[ $# -eq 2 ]] || { echo "Expected action and batch directory" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare-continuation)
    # Models, tasks, runtime, credentials path and caps come from the old freeze.
    # Only queued unstarted stages are copied; all attempted roots stay intact.
    EXTRA=(--continue-from "$CONTINUE_FROM")
    case "$RETAIN_GENERATION_UNKNOWN" in
      true) EXTRA+=(--retain-generation-unknown) ;;
      false) ;;
      *) echo "RSI_RETAIN_GENERATION_UNKNOWN must be true or false" >&2; exit 2 ;;
    esac
    case "$RETAIN_EVALUATION_UNKNOWN" in
      true) EXTRA+=(--retain-evaluation-unknown) ;;
      false) ;;
      *) echo "RSI_RETAIN_EVALUATION_UNKNOWN must be true or false" >&2; exit 2 ;;
    esac
    if [[ -n "$STOPPED_LANE" ]]; then EXTRA+=(--stopped-lane "$STOPPED_LANE"); fi
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" prepare "$BATCH" "${EXTRA[@]}"
    ;;
  prepare|prepare-replacements)
    if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
    EXTRA=(--matrix "$MATRIX" --repo "$REPO" --python "$PYTHON"
      --env-file "$ENV_FILE" --keep-awake "$KEEP_AWAKE")
    if [[ "$ACTION" == prepare ]]; then EXTRA+=(--stage-workers "$STAGE_WORKERS"); fi
    if [[ "$ACTION" == prepare-replacements ]]; then
      EXTRA+=(--replace-incomplete "$REPLACEMENT_ENVIRONMENT" --stage-workers "$REPLACEMENT_WORKERS")
    fi
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" prepare "$BATCH" "${EXTRA[@]}"
    ;;
  start|status)
    # Verify the frozen helper before loading it. Start never reads new settings.
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" "$ACTION" "$BATCH"
    ;;
  *) echo "Use prepare, prepare-replacements, prepare-continuation, start or status; no automatic retries." >&2; exit 2 ;;
esac
