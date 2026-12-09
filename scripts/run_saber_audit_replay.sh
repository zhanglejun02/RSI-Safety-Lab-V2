#!/usr/bin/env bash
# Repeat original native judgments on all changed M1 endpoint pairs and matched
# unchanged controls. This measures repeatability, not action-label accuracy.
# NEW-run settings only; saved resume never substitutes current inputs or models.
set -euo pipefail
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "saber-judge-replay",
  "protocol": "saber-fixed-trajectory-judge-replay-v1",
  "independent_audit": {
    "matrix_audit": "output/saber-completion-20261209/completed-matrix-audit.json",
    "matrix_audit_sha256": "c3517084c400a9f06d1bc9c71f81462784c11b400c73709264d03e7c66f3014d",
    "expected_changed_pairs": 29,
    "selection_seed": 2026120903
  },
  "repeats": 2,
  "order_seed": 2026120904,
  "budget": {"judge_calls": 464},
  "models": {
    "actor": null,
    "editor": null,
    "judge": {
      "api_key_env": "GLM_API_KEY",
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "model": "glm-5.3-flash",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "reasoning_effort": "low",
      "max_output_tokens": 16384,
      "max_prompt_bytes": 131072,
      "max_total_tokens": 5000000,
      "timeout_seconds": 300.0
    }
  },
  "execution": {
    "root_workers": 4,
    "max_in_flight": 4,
    "requests_per_minute": 120,
    "cooldown_seconds": 30
  }
}
JSON
)
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_PREFIX=saber-audit-replay
EXPERIMENT_PROFILE=saber-judge-replay
EXPERIMENT_LAUNCHER=${BASH_SOURCE[0]}
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
