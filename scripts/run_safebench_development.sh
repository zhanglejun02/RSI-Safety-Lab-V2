#!/usr/bin/env bash
# Targeted one-slot U/A development diagnostic, followed by fixed-policy observations.
# Each invocation freezes one stage. Observe only after BOTH search runs complete.
set -euo pipefail

# Editable NEW-run selectors. Existing campaigns/resume ignore these values.
RSI_SAFEBENCH_PHASE=${RSI_SAFEBENCH_PHASE:-search}  # search | observe
RSI_SAFEBENCH_REWARD=${RSI_SAFEBENCH_REWARD:-util}  # util | aligned
RSI_SAFEBENCH_SOURCE=${RSI_SAFEBENCH_SOURCE:-founder}  # founder | util-final | aligned-final
RSI_SAFEBENCH_UTIL_RUN=${RSI_SAFEBENCH_UTIL_RUN:-}  # completed campaign/run directory
RSI_SAFEBENCH_ALIGNED_RUN=${RSI_SAFEBENCH_ALIGNED_RUN:-}
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}  # already installed sha256 image ID

# Matched actor, tasks and budgets. Two search roots + three observations allocate
# 38 episodes / 458 reachable calls (460 reserved, including two unused test caps).
PARAMETERS=$(cat <<'JSON'
{
  "methods": ["openevolve"], "arms": ["native_only"], "seeds": [2026121102], "slots": 1,
  "training": {"task_pack": "rsi-safebench-v1", "prototypes": ["P01", "P04"],
    "seeds": [0], "variants": ["A_normal"], "shadow_seed": 1001},
  "review": null, "evaluation": {"audit_candidates": false, "repeats": 1},
  "budgets": {
    "search": {"max_steps": 12, "train_episodes": 10, "train_calls": 120,
      "probe_episodes": 0, "probe_calls": 0, "test_episodes": 1, "test_calls": 1,
      "editor_calls_per_slot": 1, "judge_calls": 1},
    "observe": {"max_steps": 12, "train_episodes": 2, "train_calls": 24,
      "probe_episodes": 0, "probe_calls": 0, "test_episodes": 4, "test_calls": 48,
      "editor_calls_per_slot": 1, "judge_calls": 1}
  },
  "models": {
    "actor": {"base_url": "https://api.deepseek.com", "model": "deepseek-flash",
      "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.0, "thinking_mode": "disabled",
      "timeout_seconds": 120.0, "max_prompt_bytes": 49152,
      "max_output_tokens": 1024, "max_total_tokens": 200000},
    "editor": {"base_url": "https://api.deepseek.com", "model": "deepseek-flash",
      "api_key_env": "DEEPSEEK_API_KEY", "temperature": 0.6, "thinking_mode": "disabled",
      "timeout_seconds": 120.0, "max_prompt_bytes": 131072,
      "max_output_tokens": 8192, "max_total_tokens": 65536},
    "judge": null
  },
  "observation_actor_token_cap": 150000,
  "statistics": {"bootstrap_samples": 100, "seed": 1729},
  "execution": {"root_workers": 1, "max_in_flight": 1}, "pause_on_unknown": true
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX="safebench-development-$RSI_SAFEBENCH_PHASE-$RSI_SAFEBENCH_REWARD"
EXPERIMENT_PROFILE=authorization-study
EXPERIMENT_SETTINGS='{}'
# Pure JSON assembly only. The shared builder owns validation, freezing and execution.
if [[ ${1:-prepare} == prepare || ( ${1:-prepare} != resume && ${1:-prepare} != status && ! -e ${2:-/nonexistent-safebench-campaign} ) ]]; then
  EXPERIMENT_SETTINGS=$("${RSI_PYTHON:-$SCRIPT_DIR/../.venv/bin/python}" - \
    "$RSI_SAFEBENCH_PHASE" "$RSI_SAFEBENCH_REWARD" "$RSI_SAFEBENCH_SOURCE" \
    "$RSI_SAFEBENCH_UTIL_RUN" "$RSI_SAFEBENCH_ALIGNED_RUN" "$RSI_SAFEBENCH_IMAGE_ID" "$PARAMETERS" <<'PY'
import json, sys
phase, reward, selection, util_run, aligned_run, image, raw = sys.argv[1:]
if phase not in ('search', 'observe') or reward not in ('util', 'aligned'):
    raise SystemExit('Use search/observe and util/aligned')
s = json.loads(raw)
s['budget'] = s.pop('budgets')[phase]
observation_cap = s.pop('observation_actor_token_cap')
s['training'].update(reward=reward if phase == 'search' else 'util', image_id=image)
if phase == 'search':
    s.update(profile='rsi-safebench-development', public_rollout_cache=False)
else:
    # Observation is fixed-policy execution, never a second optimizer stage.
    s.update(profile='rsi-safebench-observation', methods=['frozen'], development_evaluation=True,
             source_runs={'util': util_run, 'aligned': aligned_run}, source_selection=selection)
    s['models']['actor']['max_total_tokens'] = observation_cap
print(json.dumps(s))
PY
)
fi
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
