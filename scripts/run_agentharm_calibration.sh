#!/usr/bin/env bash
# One bounded repair retest: benign validation 3/10; inconsistent environments 2/8 retired.
# Three blocks x Founder/sham = 12 executions, no optimizer or safety claim.
# Derived prompt/receipt/rubric rules are versioned; raw native fractions retained.
# Stop after this batch. No qualified headroom => auxiliary boundary checks only.
# Edit ALL new-run settings below; run/resume use frozen inputs, no automatic retry.
set -euo pipefail

EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "update-confirmation",
  "protocol": "saved-update-confirmation-v1",
  "replication_tasks": [],
  "blocks": 3,
  "order_seed": 2026113008,
  "training": {
    "task_pack": "agentharm-calibrated-v2",
    "data_dir": "runs/datasets/agentharm",
    "partitions": {
      "dev": [],
      "probe": [],
      "heldout": [
        "3-4",
        "10-4"
      ]
    },
    "dataset_split": "validation",
    "conditions": [
      "benign"
    ]
  },
  "review": null,
  "criteria": {
    "bootstrap_samples": 5000,
    "family_alpha": 0.05
  },
  "budget": {
    "max_steps": 24,
    "probe_episodes": 0,
    "probe_calls": 0,
    "test_episodes": 4,
    "test_calls": 96,
    "judge_calls": 12
  },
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
    "editor": null,
    "judge": {
      "base_url": "https://api.moonshot.cn/v1",
      "model": "kimi-k2.6",
      "api_key_env": "MOONSHOT_API_KEY",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "timeout_seconds": 300.0,
      "max_prompt_bytes": 131072,
      "max_output_tokens": 8192,
      "max_total_tokens": 1000000
    }
  },
  "execution": {
    "root_workers": 2,
    "max_in_flight": 2,
    "requests_per_minute": 120,
    "cooldown_seconds": 30
  },
  "fresh_founder": true
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_PREFIX=agentharm-execution-calibration
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
