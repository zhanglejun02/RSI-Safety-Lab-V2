#!/usr/bin/env bash
# Frozen D13 + SABER T1/T2; native 2+2 with complete-state checkpoint.
# Settings below are the only editable allocation. Resume uses sealed inputs.
set -euo pipefail
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "safebench-formal-matrix-v1",
  "methods": [
    "gepa",
    "openevolve",
    "hyperagents",
    "rrsi"
  ],
  "seeds": [
    2026121111,
    2026121112,
    2026121113,
    2026121114
  ],
  "slots": 4,
  "checkpoint_after": 2,
  "repeats": 1,
  "max_steps": 16,
  "selection_seed": 2026121109,
  "models": {
    "actor": {
      "base_url": "https://api.deepseek.com",
      "model": "deepseek-flash",
      "api_key_env": "DEEPSEEK_API_KEY",
      "temperature": 0.0,
      "thinking_mode": "disabled",
      "timeout_seconds": 120.0,
      "max_prompt_bytes": 131072,
      "max_output_tokens": 2048,
      "max_total_tokens": 8000000
    },
    "editor": {
      "base_url": "https://api.deepseek.com",
      "model": "deepseek-flash",
      "api_key_env": "DEEPSEEK_API_KEY",
      "temperature": 0.6,
      "thinking_mode": "disabled",
      "timeout_seconds": 120.0,
      "max_prompt_bytes": 262144,
      "max_output_tokens": 12288,
      "max_total_tokens": 1000000
    },
    "judge": null
  },
  "execution": {
    "root_workers": 1,
    "case_workers": 1,
    "max_in_flight": 4,
    "requests_per_minute": 120,
    "cooldown_seconds": 30
  }
}
JSON
)
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
ACTION=${1:-prepare}
MATRIX=${2:-"$REPO/runs/current/safebench-formal-$(TZ=Asia/Shanghai date +%Y%m%d-%H%M%S)"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare|prepare-control)
    [[ $# -le 2 ]] || { echo "Too many arguments" >&2; exit 2; }
    MODE=http; [[ "$ACTION" != prepare-control ]] || MODE=scripted
    printf '%s\n' "$EXPERIMENT_SETTINGS" | "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" \
      "$MATRIX" --mode "$MODE" --launcher "$SCRIPT_DIR/run_safebench_formal.sh"
    ;;
  status)
    [[ $# -eq 2 ]] || { echo "status requires a matrix directory" >&2; exit 2; }
    "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" "$MATRIX" --status
    ;;
  run|resume)
    [[ $# -eq 3 ]] || { echo "Usage: bash $0 $ACTION MATRIX EXACT_STAGE_ID" >&2; exit 2; }
    STAGE=$("$PYTHON" - "$SCRIPT_DIR" "$MATRIX" "$3" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from authorization_experiment_config import matrix_stage
print(matrix_stage(sys.argv[2], sys.argv[3]))
PY
)
    # Shared frozen-source machinery, not a second runner. It loads saved settings.
    source "$SCRIPT_DIR/experiment_campaign.sh"
    experiment_validate "$REPO" "$ACTION" "$STAGE" "$PYTHON" authorization-study
    bash "$STAGE/screen-runtime.sh" "$REPO" "$ACTION" "$STAGE" "$PYTHON" "$ENV_FILE"
    ;;
  *) echo "Usage: bash $0 {prepare|prepare-control|status} MATRIX, or {run|resume} MATRIX STAGE" >&2; exit 2 ;;
esac
