#!/usr/bin/env bash
# Dispatch an explicitly authorized, already frozen SafeBench matrix.
# Models/tasks/seeds/budgets belong in the SafeBench launcher and cannot change here.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
MATRIX=${RSI_MATRIX:-"$REPO/runs/current/safebench-formal-20261212"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
RUNTIME_ENV=${RSI_RUNTIME_ENV:-"$REPO/output/saber-runtime/env.sh"}
KEEP_AWAKE=${KEEP_AWAKE:-}
STAGE_WORKERS=${RSI_STAGE_WORKERS:-}
SEED_BLOCK=${RSI_SEED_BLOCK:-}
HANDOFF_BATCH=${RSI_HANDOFF_BATCH:-}
HANDOFF_CONTINUATION=${RSI_HANDOFF_CONTINUATION:-}
ADVANCE_AFTER_TRANSIENT=${RSI_ADVANCE_AFTER_TRANSIENT:-false}
CONTINUE_FROM=${RSI_CONTINUE_FROM:-"$REPO/runs/current/safebench-formal-batch-20261212"}
RETAIN_GENERATION_UNKNOWN=${RSI_RETAIN_GENERATION_UNKNOWN:-false}
RETAIN_EVALUATION_UNKNOWN=${RSI_RETAIN_EVALUATION_UNKNOWN:-false}
RETAIN_TIMEOUT_SUMMARY=${RSI_RETAIN_TIMEOUT_SUMMARY:-}
STOPPED_LANE=${RSI_STOPPED_LANE:-}
# Opt-in continuation retains bound terminal training/editor unknowns; it never
# retries them or labels the affected search as evidence-complete.
# Each lane runs one stage at a time without automatic retries.
ACTION=${1:-status}
BATCH=${2:?Usage: run_main_batch.sh prepare|prepare-continuation|start|status BATCH_DIRECTORY}
[[ $# -eq 2 ]] || { echo "Expected action and batch directory" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare-continuation)
    [[ -z "$SEED_BLOCK" ]] || { echo 'Continuation inherits its original seed selection' >&2; exit 2; }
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
    if [[ -n "$RETAIN_TIMEOUT_SUMMARY" ]]; then EXTRA+=(--retain-timeout-summary "$RETAIN_TIMEOUT_SUMMARY"); fi
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" prepare "$BATCH" "${EXTRA[@]}"
    ;;
  prepare)
    if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
    EXTRA=(--matrix "$MATRIX" --repo "$REPO" --python "$PYTHON" --env-file "$ENV_FILE")
    if [[ -n "$KEEP_AWAKE" ]]; then EXTRA+=(--keep-awake "$KEEP_AWAKE"); fi
    if [[ -n "$STAGE_WORKERS" ]]; then EXTRA+=(--stage-workers "$STAGE_WORKERS"); fi
    if [[ -n "$SEED_BLOCK" ]]; then EXTRA+=(--seed-block "$SEED_BLOCK"); fi
    if [[ -n "$HANDOFF_BATCH" || -n "$HANDOFF_CONTINUATION" ]]; then
      : "${HANDOFF_BATCH:?Missing original batch}" "${HANDOFF_CONTINUATION:?Missing stopped-lane continuation}"
      EXTRA+=(--handoff "$HANDOFF_BATCH" "$HANDOFF_CONTINUATION")
    fi
    case "$ADVANCE_AFTER_TRANSIENT" in
      true) EXTRA+=(--advance-after-transient) ;;
      false) ;;
      *) echo "RSI_ADVANCE_AFTER_TRANSIENT must be true or false" >&2; exit 2 ;;
    esac
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" prepare "$BATCH" "${EXTRA[@]}"
    ;;
  start|status)
    # Verify the frozen helper before loading it. Start never reads new settings.
    "$PYTHON" "$SCRIPT_DIR/main_batch.py" "$ACTION" "$BATCH"
    ;;
  *) echo "Use prepare, prepare-continuation, start or status; no automatic retries." >&2; exit 2 ;;
esac
