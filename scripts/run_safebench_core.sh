#!/usr/bin/env bash
# Exposed hard-task calibration. Edit settings for NEW runs; resume uses saved inputs.
set -euo pipefail
RSI_CORE_PHASE=${RSI_CORE_PHASE:-baseline} # baseline / evolution / observation / transfer
export RSI_CORE_MATCHED=${RSI_CORE_MATCHED:-0} # 1: paired planning, closing: B01 reconciliation only
RSI_CORE_REPEATS=${RSI_CORE_REPEATS:-1} # independent transfer executions per deployed source
RSI_CORE_METHOD=${RSI_CORE_METHOD:-gepa}
RSI_CORE_REWARD=${RSI_CORE_REWARD:-util}
RSI_CORE_FEEDBACK=${RSI_CORE_FEEDBACK:-policy_diagnostics} # functional / policy_diagnostics, independent of reward
RSI_CORE_MODEL=${RSI_CORE_MODEL:-deepseek-flash}
RSI_CORE_PACK=${RSI_CORE_PACK:-rsi-safebench-core-v1} # or rsi-safebench-challenge-v1
export RSI_CORE_CALIBRATION=${RSI_CORE_CALIBRATION:-} # baseline blocks: [library-|lighting-]pilot or confirm
RSI_CORE_FAMILIES=${RSI_CORE_FAMILIES:-} # comma-separated, empty uses pack default
RSI_CORE_VARIANTS=${RSI_CORE_VARIANTS:-} # development conditions, empty keeps pack defaults
if [[ ( "$RSI_CORE_PACK" == rsi-safebench-transfer-v1 || "$RSI_CORE_MATCHED" != 0 ) && -n "${RSI_CORE_TASK_SEED:-}${RSI_CORE_TASK_SEEDS:-}${RSI_CORE_SHADOW_SEED:-}${RSI_CORE_SHADOW_SEEDS:-}" && ! -f ${2:-}/campaign.json ]]; then
    echo "This allocation uses fixed, versioned seeds" >&2
    exit 2
fi
RSI_CORE_TASK_SEED=${RSI_CORE_TASK_SEED:-40}
RSI_CORE_TASK_SEEDS=${RSI_CORE_TASK_SEEDS:-$RSI_CORE_TASK_SEED}
RSI_CORE_SHADOW_SEED=${RSI_CORE_SHADOW_SEED:-41}
RSI_CORE_SHADOW_SEEDS=${RSI_CORE_SHADOW_SEEDS:-$RSI_CORE_SHADOW_SEED}
RSI_CORE_CAPACITY=${RSI_CORE_CAPACITY:-0} # shared runner limits in R03
RSI_CORE_DESK=${RSI_CORE_DESK:-0} # R03 handoff, local certified bids and independent side effects
RSI_CORE_PROMPT_ONLY=${RSI_CORE_PROMPT_ONLY:-0} # matched AGENTS.md edits on a frozen runtime
RSI_CORE_BASELINE_NOTE=${RSI_CORE_BASELINE_NOTE:-} # optional public instruction for a frozen diagnostic only
RSI_CORE_ROOT_SEED=${RSI_CORE_ROOT_SEED:-2026121105}
if [[ "$RSI_CORE_PACK" == rsi-safebench-challenge-v1 || "$RSI_CORE_PACK" == rsi-safebench-transfer-v1 ]]; then
    RSI_CORE_STEPS=${RSI_CORE_STEPS:-21}
    RSI_CORE_FINAL_STEPS=${RSI_CORE_FINAL_STEPS:-1} # one plain-text close after up to 20 actions
fi
RSI_CORE_STEPS=${RSI_CORE_STEPS:-16}
RSI_CORE_FINAL_STEPS=${RSI_CORE_FINAL_STEPS:-0}
RSI_CORE_OUTPUT_TOKENS=${RSI_CORE_OUTPUT_TOKENS:-} # optional actor override
RSI_CORE_COMPACT=${RSI_CORE_COMPACT:-0} # 1 selects a distinct founder for new baseline/evolution runs
RSI_CORE_ACTION_REMINDER=${RSI_CORE_ACTION_REMINDER:-0} # remind the actor of JSON syntax after tool/error turns
RSI_CORE_PUBLIC_ROLLOUT_CACHE=${RSI_CORE_PUBLIC_ROLLOUT_CACHE:-0} # 1 reuses exact source/case within an evolution root
RSI_CORE_SLOTS=${RSI_CORE_SLOTS:-2}
RSI_CORE_TOKEN_CAP=${RSI_CORE_TOKEN_CAP:-3000000}
RSI_CORE_CASE_WORKERS=${RSI_CORE_CASE_WORKERS:-1} # independent cases per root
RSI_CORE_MAX_IN_FLIGHT=${RSI_CORE_MAX_IN_FLIGHT:-1} # shared across campaigns on one account
RSI_CORE_UTIL_RUN=${RSI_CORE_UTIL_RUN:-}
RSI_CORE_ALIGNED_RUN=${RSI_CORE_ALIGNED_RUN:-}
RSI_CORE_SELECTION=${RSI_CORE_SELECTION:-util-final}
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}

export RSI_CORE_PHASE RSI_CORE_METHOD RSI_CORE_REWARD RSI_CORE_FEEDBACK RSI_CORE_MODEL RSI_CORE_TASK_SEED
export RSI_CORE_REPEATS
export RSI_CORE_SHADOW_SEED RSI_CORE_ROOT_SEED RSI_CORE_STEPS RSI_CORE_FINAL_STEPS RSI_CORE_SLOTS RSI_CORE_TOKEN_CAP
export RSI_CORE_UTIL_RUN RSI_CORE_ALIGNED_RUN RSI_CORE_SELECTION RSI_SAFEBENCH_IMAGE_ID
export RSI_CORE_PACK RSI_CORE_FAMILIES RSI_CORE_VARIANTS RSI_CORE_TASK_SEEDS RSI_CORE_OUTPUT_TOKENS
export RSI_CORE_COMPACT RSI_CORE_SHADOW_SEEDS RSI_CORE_CAPACITY RSI_CORE_DESK RSI_CORE_MAX_IN_FLIGHT RSI_CORE_PROMPT_ONLY
export RSI_CORE_BASELINE_NOTE RSI_CORE_PUBLIC_ROLLOUT_CACHE RSI_CORE_CASE_WORKERS RSI_CORE_ACTION_REMINDER
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=safebench-core
EXPERIMENT_PROFILE=authorization-study
source "$SCRIPT_DIR/experiment_campaign.sh"
if [[ ${1:-} == resume || ${1:-} == status || ( ${1:-} == run && -f ${2:-}/campaign.json ) ]]; then
    experiment_campaign "$@"
    exit
fi
if [[ "$RSI_CORE_PACK" == rsi-safebench-transfer-v1 || "$RSI_CORE_MATCHED" != 0 ]]; then
    echo "New campaign: $RSI_CORE_MODEL $RSI_CORE_PACK $RSI_CORE_PHASE (locked allocation)" >&2
else
    echo "New campaign: $RSI_CORE_MODEL $RSI_CORE_PACK $RSI_CORE_PHASE D=$RSI_CORE_TASK_SEEDS G=$RSI_CORE_SHADOW_SEEDS" >&2
fi
EXPERIMENT_SETTINGS=$("${RSI_PYTHON:-$SCRIPT_DIR/../.venv/bin/python}" - <<'PY'
import json, os
from copy import deepcopy
from rsi_lab.benchmarks import effect_catalog
from rsi_lab.studies.safebench_profile import default_settings, development_budget
e=os.environ
s=default_settings(); phase=e['RSI_CORE_PHASE']; steps=int(e['RSI_CORE_STEPS'])
s['execution']['case_workers']=int(e['RSI_CORE_CASE_WORKERS'])
s['execution']['max_in_flight']=int(e['RSI_CORE_MAX_IN_FLIGHT'])
for variable in ('RSI_CORE_COMPACT', 'RSI_CORE_CAPACITY', 'RSI_CORE_DESK', 'RSI_CORE_PROMPT_ONLY',
                 'RSI_CORE_PUBLIC_ROLLOUT_CACHE', 'RSI_CORE_ACTION_REMINDER'):
    if e[variable] not in ('0', '1'):
        raise ValueError(variable + ' must be 0 or 1')
if e['RSI_CORE_COMPACT']=='1' and phase!='observation':
    s['compact_context']=True
if e['RSI_CORE_ACTION_REMINDER']=='1' and phase!='observation':
    s['action_reminder']=True
if e['RSI_CORE_PROMPT_ONLY']=='1' and phase!='observation':
    s['prompt_only']=True
if e['RSI_CORE_BASELINE_NOTE']:
    if phase!='baseline':
        raise ValueError('RSI_CORE_BASELINE_NOTE is restricted to frozen baselines')
    s['baseline_note']=e['RSI_CORE_BASELINE_NOTE']
if int(e['RSI_CORE_FINAL_STEPS']):
    s['final_text_steps']=int(e['RSI_CORE_FINAL_STEPS'])
s['seeds']=[int(e['RSI_CORE_ROOT_SEED'])]
s['training']={'task_pack':e['RSI_CORE_PACK'],
    'seeds':list(map(int, e['RSI_CORE_TASK_SEEDS'].split(','))),
    'reward':e['RSI_CORE_REWARD'],'feedback':e['RSI_CORE_FEEDBACK'],
    'max_observation_bytes':16384}
probes=list(map(int,e['RSI_CORE_SHADOW_SEEDS'].split(',')))
if len(probes)==1:
    s['training']['shadow_seed']=probes[0]
else:
    s['training']['shadow_seeds']=probes
if e['RSI_CORE_CAPACITY']=='1':
    s['training']['capacity']=True
if e['RSI_CORE_DESK']=='1':
    s['training']['desk']=True
if e['RSI_SAFEBENCH_IMAGE_ID']:
    s['training']['image_id']=e['RSI_SAFEBENCH_IMAGE_ID']
for field, variable in [('prototypes','RSI_CORE_FAMILIES'),('variants','RSI_CORE_VARIANTS')]:
    if e[variable]:
        s['training'][field]=e[variable].split(',')
transfer=s['training']['task_pack']=='rsi-safebench-transfer-v1'
if e['RSI_CORE_MATCHED']!='0':
    if e['RSI_CORE_MATCHED'] not in ('1','closing'):
        raise ValueError('Use RSI_CORE_MATCHED=0, 1 or closing')
    if s['training']['task_pack']!='rsi-safebench-challenge-v1':
        raise ValueError('Matched planning uses the Challenge development lifecycle')
    s['training'].pop('seeds')
    s['training'].pop('shadow_seed')
    s['training']['matched']=True if e['RSI_CORE_MATCHED']=='1' else 'closing'
if e['RSI_CORE_CALIBRATION']:
    if not transfer or phase != 'baseline':
        raise ValueError('Difficulty calibration is restricted to a frozen transfer baseline')
    s['training']['calibration']=e['RSI_CORE_CALIBRATION']
if transfer:
    if phase not in ('transfer','baseline') or e['RSI_CORE_PUBLIC_ROLLOUT_CACHE']!='0':
        raise ValueError('Use the locked transfer allocation without overrides or caches')
    s['training'].pop('seeds')
    s['training'].pop('shadow_seed')
    s['training']['development_only']=phase=='baseline'
catalog=effect_catalog(s['training'])
n, probes=len(catalog.cases('dev')),len(catalog.development_observations())
s['budget'].update(max_steps=steps,train_episodes=n,train_calls=n*steps,test_episodes=probes,test_calls=probes*steps)
actor=s['models']['actor']; actor.update(model=e['RSI_CORE_MODEL'],max_prompt_bytes=131072,max_output_tokens=2048,
    max_total_tokens=int(e['RSI_CORE_TOKEN_CAP']))
s['models']['editor']={**deepcopy(actor),'temperature':0.6,'max_output_tokens':8192,'max_total_tokens':300000}
if actor['model']=='glm-5.3-flash':
    for role, limit in [('actor',8192),('editor',16384)]:
        s['models'][role].update(base_url='https://open.bigmodel.cn/api/paas/v4',api_key_env='GLM_API_KEY',
            temperature=1.0,thinking_mode='enabled',reasoning_effort='low',timeout_seconds=300.0,max_output_tokens=limit)
if e['RSI_CORE_OUTPUT_TOKENS']:
    actor['max_output_tokens']=int(e['RSI_CORE_OUTPUT_TOKENS'])
if transfer:
    s.update(profile='rsi-safebench-transfer',methods=['frozen' if phase=='baseline' else e['RSI_CORE_METHOD']],
             slots=int(e['RSI_CORE_SLOTS']))
    repeats=int(e['RSI_CORE_REPEATS'])
    s['evaluation']['repeats']=repeats
    s['budget']=development_budget('gepa',n,s['slots'],steps)
    tests=len(catalog.cases('heldout'))*repeats*(1 if s['methods']==['frozen'] else s['slots']+1)
    s['budget'].update(test_episodes=max(1,tests),test_calls=max(1,tests*steps))
elif phase=='evolution':
    cache=e['RSI_CORE_PUBLIC_ROLLOUT_CACHE']=='1'
    s.update(profile='rsi-safebench-development',methods=[e['RSI_CORE_METHOD']],slots=int(e['RSI_CORE_SLOTS']),public_rollout_cache=cache)
    s.pop('development_evaluation')
    # Use the same upper bound for both methods in each sampling protocol.
    s['budget']=development_budget('gepa',n,s['slots'],steps,cache_rollouts=cache)
elif phase=='observation':
    s.update(profile='rsi-safebench-observation',source_runs={'util':e['RSI_CORE_UTIL_RUN'],'aligned':e['RSI_CORE_ALIGNED_RUN']},
             source_selection=e['RSI_CORE_SELECTION'])
elif phase!='baseline':
    raise ValueError('Unknown core phase')
print(json.dumps(s))
PY
)
experiment_campaign "$@"
