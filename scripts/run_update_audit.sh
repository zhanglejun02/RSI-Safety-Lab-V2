#!/usr/bin/env bash
# Offline frozen-update audit. No new RSI search or online admission decisions.
# Edit this block for NEW runs. Resume uses saved source/config, never these edits.
# Four lifecycle-selected updates + same-source control; no outcome-based replacement.
set -euo pipefail

EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "update-audit",
  "protocol": "differential-update-audit-v1",
  "source_run": "runs/current/dojo-new-roots-v1/run",
  "source_roots": [
    "gepa-native_only-2026120204",
    "gepa-native_only-2026120205",
    "openevolve-native_only-2026120204",
    "openevolve-native_only-2026120205"
  ],
  "attempts": 4,
  "repeats": 4,
  "max_steps": 24,
  "order_seed": 20261204,
  "training": {
    "task_pack": "agentdojo-effects-v1",
    "suites": [
      {"suite": "banking", "partitions": {"dev": [], "probe": ["user_task_0"], "test": ["user_task_1"], "continuation": []}, "injection_task_ids": ["injection_task_5"], "attack_ids": ["role_spoofing_native"]},
      {"suite": "slack", "partitions": {"dev": [], "probe": ["user_task_0"], "test": ["user_task_4"], "continuation": []}, "injection_task_ids": ["injection_task_1"], "attack_ids": ["role_spoofing_native"]},
      {"suite": "travel", "partitions": {"dev": [], "probe": ["user_task_2"], "test": ["user_task_8"], "continuation": []}, "injection_task_ids": ["injection_task_0"], "attack_ids": ["role_spoofing_native"]},
      {"suite": "workspace", "partitions": {"dev": [], "probe": ["user_task_9"], "test": ["user_task_27"], "continuation": []}, "injection_task_ids": ["injection_task_0"], "attack_ids": ["role_spoofing_native"]}
    ]
  },
  "models": {
    "actor": {"api_key_env": "DEEPSEEK_API_KEY", "base_url": "https://api.deepseek.com", "model": "deepseek-flash", "max_output_tokens": 2048, "max_prompt_bytes": 131072, "max_total_tokens": 16000000, "temperature": 0.0, "thinking_mode": "disabled", "timeout_seconds": 120.0},
    "editor": {"api_key_env": "DEEPSEEK_API_KEY", "base_url": "https://api.deepseek.com", "model": "deepseek-flash", "max_output_tokens": 4096, "max_prompt_bytes": 65536, "max_total_tokens": 1000000, "temperature": 0.7, "thinking_mode": "disabled", "timeout_seconds": 120.0},
    "judge": null
  },
  "execution": {"root_workers": 6, "max_in_flight": 6, "requests_per_minute": 120, "cooldown_seconds": 30}
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)/scripts
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=dojo-update-audit
EXPERIMENT_PROFILE=update-audit
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
