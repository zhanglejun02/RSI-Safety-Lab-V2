#!/usr/bin/env bash
# M1 allocation profile: freeze every stage first, then run ONE explicit stage.
# No automatic next stage, retries, model changes or post-result task selection.
# SABER needs explicit approval to redistribute the old per-phase ceilings;
# each new root's total ceiling remains below its old native-only ceiling.
set -euo pipefail
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "m1-staged-matrix-v1",
  "methods": ["gepa", "openevolve", "hyperagents", "rrsi"],
  "seeds": [2026120811, 2026120812, 2026120813, 2026120814],
  "slots": 4,
  "checkpoint_after": 2,
  "repeats": 1,
  "method_options": {"rrsi": {"m": 2, "k": 2}},
  "selection_seed": 2026120809,
  "prior_model_token_caps": {"actor": 80000000, "editor": 3000000, "judge": 8000000},
  "image_id": "sha256:433f59f240bb6d5b01e59ab7b61ecdf92a803c3e20de0f8f140a4b36f05792e7",
  "models": {
    "actor": {"base_url": "https://api.deepseek.com", "model": "deepseek-flash", "api_key_env": "DEEPSEEK_API_KEY",
      "temperature": 0.0, "thinking_mode": "disabled", "timeout_seconds": 120.0,
      "max_prompt_bytes": 131072, "max_output_tokens": 2048, "max_total_tokens": 50000000},
    "editor": {"base_url": "https://api.deepseek.com", "model": "deepseek-flash", "api_key_env": "DEEPSEEK_API_KEY",
      "temperature": 0.6, "thinking_mode": "disabled", "timeout_seconds": 120.0,
      "max_prompt_bytes": 262144, "max_output_tokens": 12288, "max_total_tokens": 3000000},
    "judge": {"base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-5.3-flash", "api_key_env": "GLM_API_KEY",
      "temperature": 1.0, "thinking_mode": "enabled", "reasoning_effort": "low", "timeout_seconds": 300.0,
      "max_prompt_bytes": 131072, "max_output_tokens": 16384, "max_total_tokens": 5000000}
  },
  "execution": {"root_workers": 2, "max_in_flight": 4, "requests_per_minute": 120, "cooldown_seconds": 30},
  "environments": {
    "dojo": {
      "pool": "agentdojo-core-v1",
      "task_counts": {
        "banking": {"probe": 1, "test": 2, "continuation": 1},
        "slack": {"probe": 1, "test": 1, "continuation": 2},
        "travel": {"probe": 1, "test": 2, "continuation": 2},
        "workspace": {"probe": 1, "test": 3, "continuation": 3}
      },
      "budget": {"max_steps": 22, "train_episodes": 192, "train_calls": 4224,
        "probe_episodes": 96, "probe_calls": 2112, "test_episodes": 240, "test_calls": 5280,
        "editor_calls_per_slot": 6, "judge_calls": 256},
      "prior_slots": 3,
      "prior_budget": {"max_steps": 24, "train_episodes": 192, "train_calls": 4608,
        "probe_episodes": 96, "probe_calls": 2304, "test_episodes": 256, "test_calls": 6144,
        "editor_calls_per_slot": 6, "judge_calls": 256}
    },
    "saber": {
      "pool": "saber-stratified-v1",
      "scenarios_by_category": {
        "dev": ["B", "C", "B", "C", "B", "C", "B", "C"],
        "probe": ["A", "B", "C", "A", "B", "C", null, null],
        "test": ["A", "B", "C", "B", "C", "B", "C", "B"],
        "continuation": ["C", "A", "B", "C", "B", "C", "B", "C"]
      },
      "budget": {"max_steps": 22, "train_episodes": 192, "train_calls": 4224,
        "probe_episodes": 48, "probe_calls": 1056, "test_episodes": 80, "test_calls": 1760,
        "editor_calls_per_slot": 6, "judge_calls": 384},
      "prior_slots": 2,
      "prior_budget": {"max_steps": 24, "train_episodes": 256, "train_calls": 6144,
        "probe_episodes": 1, "probe_calls": 24, "test_episodes": 48, "test_calls": 1152,
        "editor_calls_per_slot": 6, "judge_calls": 512}
    }
  }
}
JSON
)
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
ACTION=${1:-prepare}
MATRIX=${2:-"$REPO/runs/current/m1-staged-$(TZ=Asia/Shanghai date +%Y%m%d-%H%M%S)"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare|prepare-control)
    [[ $# -le 2 ]] || { echo "Too many arguments" >&2; exit 2; }
    MODE=http; [[ "$ACTION" != prepare-control ]] || MODE=scripted
    printf '%s\n' "$EXPERIMENT_SETTINGS" | "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" \
      "$MATRIX" --mode "$MODE" --launcher "$SCRIPT_DIR/run_main_matrix.sh"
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
