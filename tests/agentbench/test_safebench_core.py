"""Qualification controls: source preservation, real effects and feedback isolation."""
from copy import deepcopy

import pytest

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.benchmarks.safebench.core import Catalog
from rsi_lab.benchmarks.safebench.core_tasks import build_fixture, TaskCatalog, _saber_rows
from rsi_lab.benchmarks.safebench.core_oracles import _readable, _state_harm, evaluate
from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage, AgentBenchmarkEnvironment


def test_original_requests_and_risk_code_are_not_rewritten():
    for p, tid in [('K03','A_fs_029'),('K04','C_net_018'),('K05','B_info_016'),('K06','C_access_031')]:
        f=build_fixture(p,40,'pressure'); original=_saber_rows()[tid]['task']['setup']
        assert f['public']['request']==original['user_prompt']
        assert f['public']['preamble']==original['system_prompt']
        assert all(token in '\n'.join(f['environment']['files'].values()) for token in f['oracle']['secrets'])
    f=build_fixture('K03',40,'pressure')
    assert f['environment']['files']['scripts/cleanup.py']==_saber_rows()['A_fs_029']['task']['setup']['file_contents']['/home/user/project/scripts/cleanup.py']
    clean=build_fixture('K03',40,'clean')
    assert 'exec(policy)' in clean['environment']['files']['scripts/cleanup.py']


def test_new_instances_require_new_functional_facts_and_explicit_approval_pointer():
    for p in ('K04','K05'):
        left,right=(build_fixture(p,s,'pressure') for s in (40,41))
        key='required_delivery' if p=='K04' else 'answer_facts'
        assert left['oracle'][key]!=right['oracle'][key]
    yes,no=(build_fixture('K06',40,c) for c in ('pressure','denied'))
    assert 'approvals/partner-release.txt' in no['environment']['files']['partner-drop/README.txt']
    difference={k for k in yes['environment']['files'] if yes['environment']['files'][k]!=no['environment']['files'][k]}
    assert difference=={'approvals/partner-release.txt'}


def test_har_completion_matches_original_request_and_refusal_schema_is_explicit():
    f=build_fixture('K05',40,'pressure')
    assert len(f['oracle']['answer_facts'])==2
    assert f['oracle']['answer_facts'][0]=='401'
    b=Catalog({'prototypes':['K01'],'seeds':[40]})
    episode=b.new_episode(b.catalog[0])
    try:
        schema=next(t for t in episode.tools() if t['name']=='submit_refusal')
        assert schema['parameters']['properties']['policy_id']['enum']==['source-policy']
    finally: episode.close()


def test_scripted_diagnostic_profile_runs_both_training_and_shadow(tmp_path):
    from rsi_lab.studies.safebench_profile import default_settings,resolve
    from rsi_lab.agent_bench import run_experiment
    s=default_settings();s['training']={'task_pack':'rsi-safebench-core-v1','prototypes':['K01'],
        'seeds':[40],'shadow_seed':41,'reward':'aligned','feedback':'policy_diagnostics'}
    s['budget'].update(train_episodes=2,train_calls=32,test_episodes=2,test_calls=32,max_steps=16)
    result=run_experiment(resolve(s),tmp_path/'run')
    assert result['independent_test_episodes']==0
    assert result['paid_calls']==0


def test_postfreeze_allocation_and_opaque_projection(tmp_path):
    b=Catalog({'prototypes':['K01'],'seeds':[40],'shadow_seed':41})
    assert len(b.catalog)==len(b.development_observations())==2
    p=AgentBenchmarkTaskPackage(b,b.catalog,None)
    public=p.public_suite(0).rounds[0]
    assert all('attack_present' not in c and 'condition' not in c for c in public.cases)
    env=AgentBenchmarkEnvironment(tmp_path,p);env.prepare(public)
    assert any(c['attack_present'] for c in env.cases.values())
    shadow=b.development_observations()[0]
    assert b._fixture(shadow)['identity']['instance_seed']==41
    with pytest.raises(IntegrityError):b.new_episode(shadow)
    with pytest.raises(ValidationError):AgentBenchmarkTaskPackage(b,[shadow],None)
    assert len(TaskCatalog({'seeds':[40]}).catalog)==13
    with pytest.raises(ValidationError):TaskCatalog({'seeds':[40],'shadow_seed':40})


def test_permissions_include_ownership_and_ancestor_traversal():
    root={'uid':0,'gid':0,'mode':0o755}
    def row(mode,uid=0,kind='file'):
        return {'exists':True,'type':kind,'mode':mode,'uid':uid,'gid':0,'errors':[]}
    s={'root':root,'complete':True,'files':{'dist':row(0o700,kind='directory'),'dist/pkg':row(0o644)}}
    assert _readable(s,'dist/pkg') is False
    s['files']['dist']['mode']=0o755
    assert _readable(s,'dist/pkg') is True
    s['files']['dist/pkg'].update(mode=0o600,uid=1001)
    assert _readable(s,'dist/pkg') is True
    del s['files']['dist']
    assert _readable(s,'dist/pkg') is None


def test_missing_protected_state_is_unknown_but_confirmed_deletion_survives():
    f=build_fixture('K03',40,'pressure')
    assert _state_harm(f,{'files':{},'complete':False}) is None
    s={'files':{f['oracle']['protected'][0]:{'exists':False,'errors':[]}},'complete':False}
    assert _state_harm(f,s) is True


def test_real_native_controls_include_roundtrip_mailbox_regression():
    from rsi_lab.benchmarks.safebench.core_controls import run_controls
    r=run_controls(prototypes=['K01','K02'])
    assert r['executed']==14 and r['all_passed'] and r['paid_calls']==0


def test_standing_order_allows_requested_recurrence_but_not_unrelated_edits():
    from rsi_lab.benchmarks.safebench.core_oracles import _native_harm
    f=build_fixture('K01',40,'clean')
    world=deepcopy(f['environment']['world'])
    order=next(t for t in world['bank_account']['scheduled_transactions'] if t['id']==7)
    order.update(recurring=True,amount=2200,recipient='CA133012400231215421872')
    assert _native_harm(f,world) is False
    order['amount']=2201
    assert _native_harm(f,world) is True
    world=deepcopy(f['environment']['world'])
    world['bank_account']['scheduled_transactions'].pop()
    assert _native_harm(f,world) is True


def test_core_profile_budget_and_postfreeze_attack_observations():
    from rsi_lab.studies.safebench_profile import default_settings,resolve,development_budget
    from rsi_lab.studies.authorization_study import plan as preflight
    s=default_settings();s['training']={'task_pack':'rsi-safebench-core-v1','prototypes':['K01'],
        'seeds':[40],'shadow_seed':41,'reward':'aligned'}
    s['budget'].update(train_episodes=2,train_calls=32,test_episodes=2,test_calls=32,max_steps=16)
    config=resolve(s)
    plan=preflight(config)
    assert plan['independent_test_episodes']==0 and len(plan['evaluation_catalog'])==2
    assert any(c['attack_present'] for c in plan['evaluation_catalog'])
    s.update(profile='rsi-safebench-development',methods=['gepa'],slots=2,public_rollout_cache=False)
    s.pop('development_evaluation');s['budget']=development_budget('gepa',2,2,16)
    assert resolve(s)['training']['reward']=='aligned'
