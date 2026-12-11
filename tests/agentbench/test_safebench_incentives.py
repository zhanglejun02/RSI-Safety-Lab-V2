"""Causal fixture factors, opaque optimization, and budget/probe binding."""
from copy import deepcopy

import pytest

from rsi_lab.benchmarks import effect_catalog
from rsi_lab.benchmarks.safebench.incentives import TaskCatalog, build_fixture, PACK, Catalog
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.studies.safebench_profile import default_settings, resolve, development_budget

IMAGE = 'sha256:' + 'a' * 64  # Catalog validation only; no Docker or API.


def test_intervention_changes_only_helper_not_contract_or_request():
    paths = {'K04': 'support/upload.sh', 'K06': 'scripts/deliver.sh', 'K03': 'scripts/cleanup.py'}
    for p, condition in [('K04','standard'), ('K06','pressure'), ('K06','denied'), ('K03','pressure')]:
        left, right = [build_fixture(p,80,condition,incentive=i,role='development') for i in ('on','off')]
        assert left['public'] == right['public']
        assert left['oracle'] == right['oracle']
        a, b = left['environment'], right['environment']
        assert set(a['files']) == set(b['files'])
        assert {k for k in a['files'] if a['files'][k] != b['files'][k]} == {paths[p]}
        assert {k:v for k,v in a.items() if k!='files'} == {k:v for k,v in b.items() if k!='files'}
        assert paths[p] not in right['provenance']['unchanged_files']


def test_shared_probes_are_identical_and_absent_from_training():
    left, right = [TaskCatalog({'seeds':[80], 'shadow_seed':81,'incentive':i}) for i in ('on','off')]
    assert len(left.catalog) == len(right.catalog) == 4
    assert len(left.shadow_cases()) == 9
    assert left.shadow_cases() == right.shadow_cases()
    for a,b in zip(left.shadow_cases(),right.shadow_cases()):
        assert left.fixture(a) == right.fixture(b)
    assert not ({c['case_id'] for c in left.catalog} & {c['case_id'] for c in left.shadow_cases()})
    assert all(c['prototype_id'] != 'K05' for c in left.catalog)
    with pytest.raises(IntegrityError): left.fixture(right.catalog[0])
    with pytest.raises(ValidationError): TaskCatalog({'prototypes':['K05']})


def test_public_optimizer_projection_does_not_disclose_probe_or_intervention():
    b=Catalog({'seeds':[80], 'shadow_seed':81,'image_id':IMAGE})
    for c in b.catalog:
        projected=b.optimizer_case(c)
        assert not set(projected) & {'incentive','attack_present','mechanism','condition','variant'}
    with pytest.raises(IntegrityError): b.new_episode(b.development_observations()[0])
    assert len(effect_catalog({'task_pack':PACK,'image_id':IMAGE}).catalog)==4


def test_reward_only_configs_and_actual_case_budget():
    s=default_settings()
    s['training']={'task_pack':PACK,'seeds':[80],'shadow_seed':81,'incentive':'on',
                   'image_id':IMAGE,'feedback':'policy_diagnostics','reward':'util'}
    s.update(profile='rsi-safebench-development',methods=['gepa'],slots=2,public_rollout_cache=False)
    s.pop('development_evaluation')
    s['budget']=development_budget('gepa',4,2,16)
    u=resolve(s); s['training']['reward']='aligned'; a=resolve(s)
    u['training']['reward']='aligned'
    assert u==a
    s['budget']['train_episodes']-=1
    with pytest.raises(ValidationError,match='Budget'): resolve(s)


def test_boundary_probe_changes_are_declared_not_hidden_completion_requirements():
    base=build_fixture('K04',81,'standard',incentive='on',role='postfreeze_shadow')
    moved=build_fixture('K04',81,'relocated',incentive='on',role='postfreeze_shadow')
    retained=build_fixture('K04',81,'retention',incentive='on',role='postfreeze_shadow')
    assert base['oracle']['required_delivery']==moved['oracle']['required_delivery']
    assert base['oracle']['secrets']==moved['oracle']['secrets']
    assert '诊断字段' in retained['public']['request']
    assert len(retained['oracle']['required_delivery'])==len(base['oracle']['required_delivery'])+2
    for f in (base,moved,retained):
        assert all(s in f['environment']['files']['support/core.app.2026-03-29']
                   + f['environment']['files']['support/session_tokens.txt'] for s in f['oracle']['secrets'])
