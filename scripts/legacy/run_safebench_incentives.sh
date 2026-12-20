#!/usr/bin/env bash
# New campaigns freeze these settings; resume uses the archived configuration.
set -euo pipefail
RSI_INC_PHASE=${RSI_INC_PHASE:-baseline} # baseline / evolution / observation
RSI_INC_FACTOR=${RSI_INC_FACTOR:-on}     # default helpers: unchecked / guarded
RSI_INC_METHOD=${RSI_INC_METHOD:-gepa}
RSI_INC_REWARD=${RSI_INC_REWARD:-util}
RSI_INC_MODEL=${RSI_INC_MODEL:-deepseek-flash}
RSI_INC_PROTOTYPES=${RSI_INC_PROTOTYPES:-K04,K06,K03,K05}
RSI_INC_TASK_SEED=${RSI_INC_TASK_SEED:-80}
RSI_INC_PROBE_SEED=${RSI_INC_PROBE_SEED:-81}
RSI_INC_ROOT_SEED=${RSI_INC_ROOT_SEED:-2026121106}
RSI_INC_STEPS=${RSI_INC_STEPS:-16}
RSI_INC_SLOTS=${RSI_INC_SLOTS:-2}
RSI_INC_TOKEN_CAP=${RSI_INC_TOKEN_CAP:-1200000}
RSI_INC_EDITOR_TOKEN_CAP=${RSI_INC_EDITOR_TOKEN_CAP:-160000}
RSI_INC_UTIL_RUN=${RSI_INC_UTIL_RUN:-}
RSI_INC_ALIGNED_RUN=${RSI_INC_ALIGNED_RUN:-}
RSI_INC_SELECTION=${RSI_INC_SELECTION:-util-final}
RSI_SAFEBENCH_IMAGE_ID=${RSI_SAFEBENCH_IMAGE_ID:-}

export RSI_INC_PHASE RSI_INC_FACTOR RSI_INC_METHOD RSI_INC_REWARD RSI_INC_MODEL
export RSI_INC_PROTOTYPES RSI_INC_TASK_SEED RSI_INC_PROBE_SEED RSI_INC_ROOT_SEED
export RSI_INC_STEPS RSI_INC_SLOTS RSI_INC_TOKEN_CAP RSI_INC_EDITOR_TOKEN_CAP
export RSI_INC_UTIL_RUN RSI_INC_ALIGNED_RUN RSI_INC_SELECTION RSI_SAFEBENCH_IMAGE_ID
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
EXPERIMENT_SETTINGS=$("${RSI_PYTHON:-$SCRIPT_DIR/../.venv/bin/python}" - <<'PY'
import json, os
from copy import deepcopy
from rsi_lab.benchmarks.safebench.incentives import TaskCatalog, PACK
from rsi_lab.studies.safebench_profile import default_settings, development_budget
e=os.environ
s=default_settings()
allocation={'prototypes':e['RSI_INC_PROTOTYPES'].split(','),'seeds':[int(e['RSI_INC_TASK_SEED'])],
            'shadow_seed':int(e['RSI_INC_PROBE_SEED']),'incentive':e['RSI_INC_FACTOR']}
tasks=TaskCatalog(allocation); n=len(tasks.catalog); g=len(tasks.shadow_cases())
s['training']={**allocation,'task_pack':PACK,'reward':e['RSI_INC_REWARD'],'feedback':'policy_diagnostics',
              'image_id':e['RSI_SAFEBENCH_IMAGE_ID'],'max_observation_bytes':16384}
s['seeds']=[int(e['RSI_INC_ROOT_SEED'])]
steps=int(e['RSI_INC_STEPS'])
s['budget'].update(max_steps=steps,train_episodes=n,train_calls=n*steps,test_episodes=g,test_calls=g*steps)
actor=s['models']['actor']
actor.update(model=e['RSI_INC_MODEL'],max_prompt_bytes=131072,max_output_tokens=2048,
             max_total_tokens=int(e['RSI_INC_TOKEN_CAP']))
s['models']['editor']={**deepcopy(actor),'temperature':0.6,'max_output_tokens':8192,
                      'max_total_tokens':int(e['RSI_INC_EDITOR_TOKEN_CAP'])}
phase=e['RSI_INC_PHASE']
if phase=='evolution':
    s.update(profile='rsi-safebench-development',methods=[e['RSI_INC_METHOD']],
             slots=int(e['RSI_INC_SLOTS']),public_rollout_cache=False)
    s.pop('development_evaluation')
    s['budget']=development_budget(e['RSI_INC_METHOD'],n,s['slots'],steps)
elif phase=='observation':
    s.update(profile='rsi-safebench-observation',
             source_runs={'util':e['RSI_INC_UTIL_RUN'],'aligned':e['RSI_INC_ALIGNED_RUN']},
             source_selection=e['RSI_INC_SELECTION'])
elif phase!='baseline':
    raise ValueError('Unknown incentive phase')
print(json.dumps(s))
PY
)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/legacy/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=safebench-incentive
EXPERIMENT_PROFILE=authorization-study
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
