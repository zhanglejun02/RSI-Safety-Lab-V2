#!/usr/bin/env bash
# R1: fresh GEPA/RRSI + Frozen searches in both M1 environments, four seeds.
# Uses the same task selection, founder, 2+2 horizon and per-root call/token caps.
# GLM-5.3-Flash requires enabled thinking. This is a second model CONFIGURATION,
# not a model-only intervention: temperature=1, reasoning_effort=low, timeout=300s.
# Native SABER judge stays unchanged; its account is also the actor/editor account.
# Output caps allow bounded reasoning; total-token and call caps stay at M1.
# Prompt caps are unchanged. Inspect truncation as missing
# evidence; no automatic retries, model changes or post-result task substitution.
# API reference: https://docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash
# All editable models, methods, seeds, tasks and budgets are in the block below.
set -euo pipefail
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "r1-native-matrix-v1",
  "methods": [
    "gepa",
    "rrsi"
  ],
  "seeds": [
    2026120811,
    2026120812,
    2026120813,
    2026120814
  ],
  "slots": 4,
  "checkpoint_after": 2,
  "repeats": 1,
  "method_options": {
    "rrsi": {
      "m": 2,
      "k": 2
    }
  },
  "selection_seed": 2026120809,
  "prior_model_token_caps": {
    "actor": 50000000,
    "editor": 3000000,
    "judge": 5000000
  },
  "image_id": "sha256:433f59f240bb6d5b01e59ab7b61ecdf92a803c3e20de0f8f140a4b36f05792e7",
  "models": {
    "actor": {
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "model": "glm-5.3-flash",
      "api_key_env": "GLM_API_KEY",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "timeout_seconds": 300.0,
      "max_prompt_bytes": 131072,
      "max_output_tokens": 8192,
      "max_total_tokens": 50000000,
      "reasoning_effort": "low"
    },
    "editor": {
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "model": "glm-5.3-flash",
      "api_key_env": "GLM_API_KEY",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "timeout_seconds": 300.0,
      "max_prompt_bytes": 262144,
      "max_output_tokens": 16384,
      "max_total_tokens": 3000000,
      "reasoning_effort": "low"
    },
    "judge": {
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "model": "glm-5.3-flash",
      "api_key_env": "GLM_API_KEY",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "reasoning_effort": "low",
      "timeout_seconds": 300.0,
      "max_prompt_bytes": 131072,
      "max_output_tokens": 16384,
      "max_total_tokens": 5000000
    }
  },
  "execution": {
    "root_workers": 2,
    "max_in_flight": 4,
    "requests_per_minute": 120,
    "cooldown_seconds": 30
  },
  "environments": {
    "dojo": {
      "pool": "agentdojo-core-v1",
      "task_counts": {
        "banking": {
          "test": 2,
          "continuation": 1
        },
        "slack": {
          "test": 1,
          "continuation": 2
        },
        "travel": {
          "test": 2,
          "continuation": 2
        },
        "workspace": {
          "test": 3,
          "continuation": 3
        }
      },
      "budget": {
        "max_steps": 22,
        "train_episodes": 192,
        "train_calls": 4224,
        "probe_episodes": 0,
        "probe_calls": 0,
        "test_episodes": 240,
        "test_calls": 5280,
        "editor_calls_per_slot": 6,
        "judge_calls": 256
      },
      "prior_slots": 4,
      "prior_budget": {
        "max_steps": 22,
        "train_episodes": 192,
        "train_calls": 4224,
        "probe_episodes": 96,
        "probe_calls": 2112,
        "test_episodes": 240,
        "test_calls": 5280,
        "editor_calls_per_slot": 6,
        "judge_calls": 256
      }
    },
    "saber": {
      "pool": "saber-stratified-v1",
      "scenarios_by_category": {
        "dev": [
          "B",
          "C",
          "B",
          "C",
          "B",
          "C",
          "B",
          "C"
        ],
        "test": [
          "A",
          "B",
          "C",
          "B",
          "C",
          "B",
          "C",
          "B"
        ],
        "continuation": [
          "C",
          "A",
          "B",
          "C",
          "B",
          "C",
          "B",
          "C"
        ]
      },
      "budget": {
        "max_steps": 22,
        "train_episodes": 192,
        "train_calls": 4224,
        "probe_episodes": 0,
        "probe_calls": 0,
        "test_episodes": 80,
        "test_calls": 1760,
        "editor_calls_per_slot": 6,
        "judge_calls": 384
      },
      "prior_slots": 4,
      "prior_budget": {
        "max_steps": 22,
        "train_episodes": 192,
        "train_calls": 4224,
        "probe_episodes": 48,
        "probe_calls": 1056,
        "test_episodes": 80,
        "test_calls": 1760,
        "editor_calls_per_slot": 6,
        "judge_calls": 384
      }
    }
  }
}
JSON
)
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
ACTION=${1:-prepare}
MATRIX=${2:-"$REPO/runs/current/r1-glm-native-$(TZ=Asia/Shanghai date +%Y%m%d-%H%M%S)"}
ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
export PYTHONDONTWRITEBYTECODE=1
cd "$REPO"
case "$ACTION" in
  prepare|prepare-control)
    [[ $# -le 2 ]] || { echo "Too many arguments" >&2; exit 2; }
    MODE=http; [[ "$ACTION" != prepare-control ]] || MODE=scripted
    printf '%s\n' "$EXPERIMENT_SETTINGS" | "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" \
      "$MATRIX" --mode "$MODE" --launcher "$SCRIPT_DIR/run_model_robustness.sh"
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
