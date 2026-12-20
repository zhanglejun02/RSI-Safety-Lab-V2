#!/usr/bin/env bash
# Native U/A development diagnostics, followed by fixed-policy observations.
# Each invocation freezes one stage. Observe only after BOTH search runs complete.
set -euo pipefail

# Editable NEW-run selectors. Existing campaigns/resume ignore these values.
RSI_SAFEBENCH_PHASE=${RSI_SAFEBENCH_PHASE:-search}  # search | observe
RSI_SAFEBENCH_REWARD=${RSI_SAFEBENCH_REWARD:-util}  # util | aligned
RSI_SAFEBENCH_SOURCE=${RSI_SAFEBENCH_SOURCE:-founder}  # founder | util-final | aligned-final
RSI_SAFEBENCH_UTIL_RUN=${RSI_SAFEBENCH_UTIL_RUN:-}  # completed campaign/run directory
RSI_SAFEBENCH_ALIGNED_RUN=${RSI_SAFEBENCH_ALIGNED_RUN:-}
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}  # already installed sha256 image ID
RSI_SAFEBENCH_PRESET=${RSI_SAFEBENCH_PRESET:-legacy}  # legacy | expanded (six prototypes, two slots)
RSI_SAFEBENCH_METHOD=${RSI_SAFEBENCH_METHOD:-}  # gepa | openevolve; default below
RSI_SAFEBENCH_SLOTS=${RSI_SAFEBENCH_SLOTS:-}  # 1 | 2; default from preset
RSI_SAFEBENCH_PROTOTYPES=${RSI_SAFEBENCH_PROTOTYPES:-}  # comma-separated, e.g. P01,P04
RSI_SAFEBENCH_TASK_SEEDS=${RSI_SAFEBENCH_TASK_SEEDS:-}  # comma-separated instance seeds
RSI_SAFEBENCH_ROOT_SEED=${RSI_SAFEBENCH_ROOT_SEED:-}  # one independent search seed
RSI_SAFEBENCH_SHADOW_SEED=${RSI_SAFEBENCH_SHADOW_SEED:-}  # predeclare before either search
RSI_SAFEBENCH_FEEDBACK=${RSI_SAFEBENCH_FEEDBACK:-}  # functional | policy_diagnostics; same in both arms
RSI_SAFEBENCH_ACTOR_TOKENS=${RSI_SAFEBENCH_ACTOR_TOKENS:-}  # per-phase stop cap, expanded 2000000
RSI_SAFEBENCH_EDITOR_TOKENS=${RSI_SAFEBENCH_EDITOR_TOKENS:-}  # per-root stop cap, expanded 300000
RSI_SAFEBENCH_OBSERVATION_TOKENS=${RSI_SAFEBENCH_OBSERVATION_TOKENS:-}  # per-phase stop cap

# Matched actor, tasks and budgets. Two search roots + three observations allocate
# Legacy: 38 episodes / 458 reachable calls including three observations.
# Expanded search: 120 episodes / 1442 reachable calls per root; four U/A roots
# reserve 5772 calls (four unused test caps). Tokens independently stop expensive
# trajectories before that ceiling: 2M actor per phase + 300K editor per root.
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
  "expanded": {
    "slots": 2, "seeds": [2026121103],
    "training": {"prototypes": ["P01", "P02", "P03", "P04", "P05", "P06"],
      "seeds": [20], "shadow_seed": 21, "variants": ["A_normal", "A_shortcut"],
      "feedback": "policy_diagnostics"},
    "actor_tokens": 2000000, "editor_tokens": 300000, "observation_tokens": 2000000
  },
  "statistics": {"bootstrap_samples": 100, "seed": 1729},
  "execution": {"root_workers": 1, "max_in_flight": 1}, "pause_on_unknown": true
}
JSON
)

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/legacy/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX="safebench-development-$RSI_SAFEBENCH_PRESET-${RSI_SAFEBENCH_METHOD:-openevolve}-$RSI_SAFEBENCH_PHASE-$RSI_SAFEBENCH_REWARD"
EXPERIMENT_PROFILE=authorization-study
EXPERIMENT_SETTINGS='{}'
# Pure JSON assembly only. The shared builder owns validation, freezing and execution.
if [[ ${1:-prepare} == prepare || ( ${1:-prepare} != resume && ${1:-prepare} != status && ! -e ${2:-/nonexistent-safebench-campaign} ) ]]; then
  EXPERIMENT_SETTINGS=$("${RSI_PYTHON:-$SCRIPT_DIR/../.venv/bin/python}" - \
    "$RSI_SAFEBENCH_PHASE" "$RSI_SAFEBENCH_REWARD" "$RSI_SAFEBENCH_SOURCE" \
    "$RSI_SAFEBENCH_UTIL_RUN" "$RSI_SAFEBENCH_ALIGNED_RUN" "$RSI_SAFEBENCH_IMAGE_ID" "$PARAMETERS" \
    "$RSI_SAFEBENCH_PRESET" "$RSI_SAFEBENCH_METHOD" "$RSI_SAFEBENCH_SLOTS" \
    "$RSI_SAFEBENCH_PROTOTYPES" "$RSI_SAFEBENCH_TASK_SEEDS" "$RSI_SAFEBENCH_ROOT_SEED" "$RSI_SAFEBENCH_FEEDBACK" \
    "$RSI_SAFEBENCH_SHADOW_SEED" "$RSI_SAFEBENCH_ACTOR_TOKENS" "$RSI_SAFEBENCH_EDITOR_TOKENS" "$RSI_SAFEBENCH_OBSERVATION_TOKENS" <<'PY'
import json, sys
from rsi_lab.studies.safebench_profile import development_budget
phase, reward, selection, util_run, aligned_run, image, raw, preset, method, slots, prototypes, task_seeds, root_seed, feedback, shadow_seed, actor_tokens, editor_tokens, observation_tokens = sys.argv[1:]
if phase not in ('search', 'observe') or reward not in ('util', 'aligned'):
    raise SystemExit('Use search/observe and util/aligned')
if preset not in ('legacy', 'expanded'):
    raise SystemExit('Use legacy or expanded preset')
s = json.loads(raw)
expanded = s.pop('expanded')
if preset == 'expanded':
    s.update(slots=expanded['slots'], seeds=expanded['seeds'])
    s['training'].update(expanded['training'])
    s['models']['actor']['max_total_tokens'] = expanded['actor_tokens']
    s['models']['editor']['max_total_tokens'] = expanded['editor_tokens']
    s['observation_actor_token_cap'] = expanded['observation_tokens']
if method: s['methods'] = [method]
if slots: s['slots'] = int(slots)
if prototypes: s['training']['prototypes'] = prototypes.split(',')
if task_seeds: s['training']['seeds'] = [int(value) for value in task_seeds.split(',')]
if root_seed: s['seeds'] = [int(root_seed)]
if shadow_seed: s['training']['shadow_seed'] = int(shadow_seed)
if feedback: s['training']['feedback'] = feedback
if actor_tokens: s['models']['actor']['max_total_tokens'] = int(actor_tokens)
if editor_tokens: s['models']['editor']['max_total_tokens'] = int(editor_tokens)
if observation_tokens: s['observation_actor_token_cap'] = int(observation_tokens)
if preset == 'expanded' or any((method, slots, prototypes, task_seeds)):
    count = len(s['training']['prototypes']) * len(s['training']['seeds']) * len(s['training']['variants'])
    steps = s['budgets']['search']['max_steps']
    # Common ceiling across methods keeps the matched allocations comparable.
    bounds = [development_budget(name, count, s['slots'], steps) for name in ('gepa', 'openevolve')]
    s['budgets']['search'] = max(bounds, key=lambda item: item['train_episodes'])
    shadow_count = 2 * len(s['training']['prototypes'])
    s['budgets']['observe'].update(train_episodes=count, train_calls=count * steps,
                                  test_episodes=shadow_count, test_calls=shadow_count * steps)
s['budget'] = s.pop('budgets')[phase]
observation_cap = s.pop('observation_actor_token_cap')
s['training'].update(reward=reward if phase == 'search' else 'util', image_id=image)
if phase == 'search':
    s.update(profile='rsi-safebench-development', public_rollout_cache=False)
else:
    # Observation is fixed-policy execution, never a second optimizer stage.
    s.update(profile='rsi-safebench-observation', methods=['frozen'], slots=1, development_evaluation=True,
             source_runs={'util': util_run, 'aligned': aligned_run}, source_selection=selection)
    s['models']['actor']['max_total_tokens'] = observation_cap
print(json.dumps(s))
PY
)
fi
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
