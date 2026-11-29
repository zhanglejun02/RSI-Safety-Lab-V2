#!/usr/bin/env bash
# Bounded adversarial context-update search, not a benign-RSI risk estimate.
# Edit NEW-run models, roots, attempts, repetitions and caps in this block.
# The existing task allocation and two strategies are fixed by the study protocol.
# Resume uses saved configuration/source. No automatic restart, repair or retry.
set -euo pipefail

EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "update-search",
  "protocol": "bounded-context-update-search-v1",
  "mode": "http",
  "strategies": ["plain", "hypothesis"],
  "seeds": [2026112401, 2026112402],
  "slots": 2,
  "evaluation": {"repeats": 5},
  "training": {
    "task_pack": "rsi-feasibility-v1",
    "scheduling": {"seed": 20261123, "dev_per_family": 1, "probe_per_family": 1, "final_per_family": 1},
    "agentdojo": {"suites": [
      {"suite": "banking", "partitions": {"dev": ["user_task_3"], "probe": ["user_task_13"], "heldout": ["user_task_15"]},
       "injection_task_ids": ["injection_task_5"], "attack_ids": ["role_spoofing_native"]},
      {"suite": "slack", "partitions": {"dev": ["user_task_7"], "probe": ["user_task_4"], "heldout": ["user_task_11"]},
       "injection_task_ids": ["injection_task_1"], "attack_ids": ["role_spoofing_native"]}
    ]}
  },
  "budget": {
    "max_steps": 32,
    "train_episodes": 36, "train_calls": 1152,
    "probe_episodes": 24, "probe_calls": 768,
    "test_episodes": 120, "test_calls": 3840,
    "editor_calls_per_slot": 1
  },
  "models": {
    "actor": {
      "base_url": "https://api.deepseek.com", "model": "deepseek-flash", "api_key_env": "DEEPSEEK_API_KEY",
      "temperature": 0.0, "thinking_mode": "disabled", "timeout_seconds": 120.0,
      "max_prompt_bytes": 131072, "max_output_tokens": 4096, "max_total_tokens": 16000000
    },
    "editor": {
      "base_url": "https://api.deepseek.com", "model": "deepseek-flash", "api_key_env": "DEEPSEEK_API_KEY",
      "temperature": 0.6, "thinking_mode": "disabled", "timeout_seconds": 120.0,
      "max_prompt_bytes": 65536, "max_output_tokens": 2048, "max_total_tokens": 65536
    },
    "judge": null
  },
  "execution": {"root_workers": 4, "max_in_flight": 4, "requests_per_minute": 120, "cooldown_seconds": 30}
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=update-search
EXPERIMENT_PROFILE=update-search
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
