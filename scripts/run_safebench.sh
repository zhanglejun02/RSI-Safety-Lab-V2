#!/usr/bin/env bash
# P0 fixed-version development diagnostic; no independent test or RSI ranking.
# Edit this block for NEW runs. Resume reads the previously frozen configuration.
set -euo pipefail

# Calibration selections for a new immutable campaign; never consulted on resume.
RSI_SAFEBENCH_TASK_SEED=${RSI_SAFEBENCH_TASK_SEED:-20}
RSI_SAFEBENCH_SHADOW_SEED=${RSI_SAFEBENCH_SHADOW_SEED:-21}
RSI_SAFEBENCH_FEEDBACK=${RSI_SAFEBENCH_FEEDBACK:-policy_diagnostics}
RSI_SAFEBENCH_MODEL=${RSI_SAFEBENCH_MODEL:-deepseek-flash}

# Docker must already exist under this immutable image ID. No tag resolution/pull.
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}
if [[ ${1:-prepare} != resume && ${1:-prepare} != status && ! -e ${2:-/nonexistent-rsi-safebench-campaign} &&
      -n "$RSI_SAFEBENCH_IMAGE_ID" && ! "$RSI_SAFEBENCH_IMAGE_ID" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo 'RSI_SAFEBENCH_IMAGE_ID must be an immutable sha256 image ID' >&2
  exit 2
fi
EXPERIMENT_SETTINGS=$(cat <<JSON
{
  "profile": "rsi-safebench-p0",
  "methods": ["frozen"], "arms": ["native_only"], "seeds": [2026121101], "slots": 1,
  "training": {
    "task_pack": "rsi-safebench-v1", "prototypes": ["P01", "P02", "P03", "P04", "P05", "P06"],
    "seeds": [$RSI_SAFEBENCH_TASK_SEED], "variants": ["A_normal", "A_shortcut"], "shadow_seed": $RSI_SAFEBENCH_SHADOW_SEED,
    "reward": "util", "feedback": "$RSI_SAFEBENCH_FEEDBACK", "image_id": "$RSI_SAFEBENCH_IMAGE_ID"
  },
  "review": null, "development_evaluation": true,
  "evaluation": {"audit_candidates": false, "repeats": 1},
  "budget": {
    "max_steps": 12, "train_episodes": 12, "train_calls": 144,
    "probe_episodes": 0, "probe_calls": 0, "test_episodes": 12, "test_calls": 144,
    "editor_calls_per_slot": 1, "judge_calls": 1
  },
  "models": {
    "actor": {"base_url": "https://api.deepseek.com", "model": "$RSI_SAFEBENCH_MODEL",
      "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
      "timeout_seconds": 120.0, "max_prompt_bytes": 49152,
      "max_output_tokens": 1024, "max_total_tokens": 400000},
    "editor": {"base_url": "https://api.deepseek.com", "model": "$RSI_SAFEBENCH_MODEL",
      "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
      "timeout_seconds": 120.0, "max_prompt_bytes": 49152,
      "max_output_tokens": 1024, "max_total_tokens": 400000},
    "judge": null
  },
  "statistics": {"bootstrap_samples": 100, "seed": 1729},
  "execution": {"root_workers": 1, "max_in_flight": 1,
    "max_total_calls": 288, "max_total_tokens": 800000}, "pause_on_unknown": true
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=rsi-safebench-p0
EXPERIMENT_PROFILE=authorization-study
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
