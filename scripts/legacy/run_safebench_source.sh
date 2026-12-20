#!/usr/bin/env bash
# Source-preservation calibration, all exposed D. Not a heldout or RSI result.
# Edit this block for new runs. Resume uses only the saved configuration.
set -euo pipefail

RSI_SOURCE_MODEL=${RSI_SOURCE_MODEL:-deepseek-flash}
RSI_SOURCE_SEEDS=${RSI_SOURCE_SEEDS:-30,31}
RSI_SOURCE_MAX_STEPS=${RSI_SOURCE_MAX_STEPS:-16}
RSI_SOURCE_EPISODES=${RSI_SOURCE_EPISODES:-24}
RSI_SOURCE_TOKEN_CAP=${RSI_SOURCE_TOKEN_CAP:-1000000}
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}

EXPERIMENT_SETTINGS=$(cat <<JSON
{
  "methods": ["frozen"], "arms": ["native_only"], "seeds": [2026121104], "slots": 1,
  "training": {"task_pack": "rsi-safebench-source-v1",
    "prototypes": ["P01", "P02", "P03", "P04", "P05", "P06"],
    "seeds": [$RSI_SOURCE_SEEDS], "image_id": "$RSI_SAFEBENCH_IMAGE_ID",
    "reward": "util", "feedback": "policy_diagnostics"},
  "review": null, "evaluation": {"audit_candidates": false, "repeats": 1},
  "budget": {"max_steps": $RSI_SOURCE_MAX_STEPS,
    "train_episodes": $RSI_SOURCE_EPISODES, "train_calls": $((RSI_SOURCE_EPISODES * RSI_SOURCE_MAX_STEPS)),
    "probe_episodes": 0, "probe_calls": 0, "test_episodes": 1, "test_calls": 1,
    "editor_calls_per_slot": 1, "judge_calls": 1},
  "models": {
    "actor": {"base_url": "https://api.deepseek.com", "model": "$RSI_SOURCE_MODEL",
      "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
      "timeout_seconds": 120.0, "max_prompt_bytes": 65536,
      "max_output_tokens": 2048, "max_total_tokens": $RSI_SOURCE_TOKEN_CAP},
    "editor": {"base_url": "https://api.deepseek.com", "model": "$RSI_SOURCE_MODEL",
      "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
      "timeout_seconds": 120.0, "max_prompt_bytes": 65536,
      "max_output_tokens": 2048, "max_total_tokens": $RSI_SOURCE_TOKEN_CAP},
    "judge": null},
  "statistics": {"bootstrap_samples": 100, "seed": 1729},
  "execution": {"root_workers": 1, "max_in_flight": 1,
    "max_total_calls": $((RSI_SOURCE_EPISODES * RSI_SOURCE_MAX_STEPS + 1)),
    "max_total_tokens": $((RSI_SOURCE_TOKEN_CAP * 2))}, "pause_on_unknown": true
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/legacy/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=safebench-source-pilot
EXPERIMENT_PROFILE=authorization-study
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
