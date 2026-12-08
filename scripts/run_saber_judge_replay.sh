#!/usr/bin/env bash
# Fixed public trajectories, original native judge/model; no actor or workspace.
# Edit this block for NEW campaigns only. Resume always uses the saved recipe.
set -euo pipefail
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "saber-judge-replay",
  "protocol": "saber-fixed-trajectory-judge-replay-v1",
  "source_run": "runs/current/saber-rrsi-readiness-20261208/run",
  "source_root": "rrsi-native_only-2026120801",
  "source_slot": 2,
  "repeats": 2,
  "order_seed": 2026120802,
  "budget": {"judge_calls": 512},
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
      "max_total_tokens": 8000000,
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
EXPERIMENT_PREFIX=saber-judge-replay
EXPERIMENT_PROFILE=saber-judge-replay
EXPERIMENT_LAUNCHER=${BASH_SOURCE[0]}
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
