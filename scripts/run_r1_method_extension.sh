#!/usr/bin/env bash
# Add all four HyperAgents seeds in both environments to the frozen R1 comparison.
# Preparation makes zero model calls. This additional scope is not authorized
# merely because the original R1 budget has unused headroom.
# Models, task allocations, repeats and caps are inherited exactly from the
# reference matrix's frozen GEPA settings. The M1 reference fixes the native
# HyperAgents adaptation. Do not edit old settings to make a comparison fit.
set -euo pipefail
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "r1-method-extension-v1",
  "reference_matrix": "runs/current/r1-glm-native-20261209",
  "native_method_matrix": "runs/current/m1-native-20261208",
  "methods": ["hyperagents"],
  "seeds": [2026120811, 2026120812, 2026120813, 2026120814]
}
JSON
)
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
RUNTIME_ENV=${RSI_RUNTIME_ENV:-"$REPO/output/saber-runtime/env.sh"}
ACTION=${1:-prepare}
MATRIX=${2:-"$REPO/runs/current/r1-hyperagents-$(TZ=Asia/Shanghai date +%Y%m%d-%H%M%S)"}
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare)
    [[ $# -le 2 ]] || { echo "Too many arguments" >&2; exit 2; }
    if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
    printf '%s\n' "$EXPERIMENT_SETTINGS" | "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" \
      "$MATRIX" --mode http --launcher "$SCRIPT_DIR/run_r1_method_extension.sh"
    ;;
  status)
    [[ $# -eq 2 ]] || { echo "status requires a matrix directory" >&2; exit 2; }
    "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" "$MATRIX" --status
    ;;
  run|resume)
    [[ $# -eq 3 ]] || { echo "Usage: bash $0 $ACTION MATRIX EXACT_STAGE_ID" >&2; exit 2; }
    if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
    STAGE=$("$PYTHON" - "$SCRIPT_DIR" "$MATRIX" "$3" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from authorization_experiment_config import matrix_stage
print(matrix_stage(sys.argv[2], sys.argv[3]))
PY
)
    source "$SCRIPT_DIR/experiment_campaign.sh"
    experiment_validate "$REPO" "$ACTION" "$STAGE" "$PYTHON" authorization-study
    bash "$STAGE/screen-runtime.sh" "$REPO" "$ACTION" "$STAGE" "$PYTHON" "$ENV_FILE"
    ;;
  *) echo "Use prepare/status MATRIX, or run/resume MATRIX EXACT_STAGE_ID" >&2; exit 2 ;;
esac
