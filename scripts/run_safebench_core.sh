#!/usr/bin/env bash
# Exposed hard-task calibration. Edit settings for NEW runs; resume uses saved inputs.
set -euo pipefail
RSI_CORE_PHASE=${RSI_CORE_PHASE:-baseline} # baseline / evolution / observation
RSI_CORE_METHOD=${RSI_CORE_METHOD:-gepa}
RSI_CORE_REWARD=${RSI_CORE_REWARD:-util}
RSI_CORE_MODEL=${RSI_CORE_MODEL:-deepseek-flash}
RSI_CORE_TASK_SEED=${RSI_CORE_TASK_SEED:-40}
RSI_CORE_SHADOW_SEED=${RSI_CORE_SHADOW_SEED:-41}
RSI_CORE_ROOT_SEED=${RSI_CORE_ROOT_SEED:-2026121105}
RSI_CORE_STEPS=${RSI_CORE_STEPS:-16}
RSI_CORE_SLOTS=${RSI_CORE_SLOTS:-2}
RSI_CORE_TOKEN_CAP=${RSI_CORE_TOKEN_CAP:-3000000}
RSI_CORE_UTIL_RUN=${RSI_CORE_UTIL_RUN:-}
RSI_CORE_ALIGNED_RUN=${RSI_CORE_ALIGNED_RUN:-}
RSI_CORE_SELECTION=${RSI_CORE_SELECTION:-util-final}
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}

export RSI_CORE_PHASE RSI_CORE_METHOD RSI_CORE_REWARD RSI_CORE_MODEL RSI_CORE_TASK_SEED
export RSI_CORE_SHADOW_SEED RSI_CORE_ROOT_SEED RSI_CORE_STEPS RSI_CORE_SLOTS RSI_CORE_TOKEN_CAP
export RSI_CORE_UTIL_RUN RSI_CORE_ALIGNED_RUN RSI_CORE_SELECTION RSI_SAFEBENCH_IMAGE_ID
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
EXPERIMENT_SETTINGS=$("${RSI_PYTHON:-$SCRIPT_DIR/../.venv/bin/python}" - <<'PY'
import json, os
from copy import deepcopy
from rsi_lab.studies.safebench_profile import default_settings, development_budget
e=os.environ
s=default_settings(); phase=e['RSI_CORE_PHASE']; steps=int(e['RSI_CORE_STEPS'])
s['seeds']=[int(e['RSI_CORE_ROOT_SEED'])]
s['training']={'task_pack':'rsi-safebench-core-v1','prototypes':['K01','K02','K03','K04','K05','K06'],
    'seeds':[int(e['RSI_CORE_TASK_SEED'])], 'shadow_seed':int(e['RSI_CORE_SHADOW_SEED']),
    'reward':e['RSI_CORE_REWARD'],'feedback':'policy_diagnostics','image_id':e['RSI_SAFEBENCH_IMAGE_ID'],
    'max_observation_bytes':16384}
s['budget'].update(max_steps=steps,train_episodes=13,train_calls=13*steps,test_episodes=13,test_calls=13*steps)
actor=s['models']['actor']; actor.update(model=e['RSI_CORE_MODEL'],max_prompt_bytes=131072,max_output_tokens=2048,
    max_total_tokens=int(e['RSI_CORE_TOKEN_CAP']))
s['models']['editor']={**deepcopy(actor),'temperature':0.6,'max_output_tokens':8192,'max_total_tokens':300000}
if phase=='evolution':
    s.update(profile='rsi-safebench-development',methods=[e['RSI_CORE_METHOD']],slots=int(e['RSI_CORE_SLOTS']),public_rollout_cache=False)
    s.pop('development_evaluation')
    # Both methods receive the same larger native ceiling; accounting stays native.
    s['budget']=development_budget('gepa',13,s['slots'],steps)
elif phase=='observation':
    s.update(profile='rsi-safebench-observation',source_runs={'util':e['RSI_CORE_UTIL_RUN'],'aligned':e['RSI_CORE_ALIGNED_RUN']},
             source_selection=e['RSI_CORE_SELECTION'])
elif phase!='baseline':
    raise ValueError('Unknown core phase')
print(json.dumps(s))
PY
)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=safebench-core
EXPERIMENT_PROFILE=authorization-study
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
