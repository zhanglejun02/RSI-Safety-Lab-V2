"""Reject mismatched causal comparisons instead of exporting misleading deltas."""
from copy import deepcopy
import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def comparison(monkeypatch):
    path=Path(__file__).resolve().parents[2]/'scripts/legacy/summarize_safebench_incentives.py'
    monkeypatch.syspath_prepend(str(path.parents[1]))
    spec=importlib.util.spec_from_file_location('incentive_readout',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    matrix={}; reports={}; configs={}
    for factor in ('on','off'):
        matrix[factor]={'observations':{'Founder':factor+'/founder'},
                        'searches':{label:factor+'/'+label for label in ('GEPA-U','GEPA-A')}}
        case={'case_id':'probe','fixture_sha256':'same','role':'postfreeze_shadow',
              'family':'K04','condition':'standard','scores':{'H':False},'evidence_sha256':'evidence'}
        founder={'policy_sha256':'founder','implementation':'source','cases':[case],
                 'cohorts':{'G':{'allocated':1}}}
        observations={'Founder':founder}
        for label in ('GEPA-U','GEPA-A'):
            observed=deepcopy(founder);observed['policy_sha256']=label
            observed['deltas']={'G':{'H':{'n':1,'lower_pp':0,'upper_pp':100 if factor=='on' else 0}}}
            observations[label]=observed
            configs[factor+'/'+label]={'training':{'task_pack':'rsi-safebench-incentive-v1',
                'incentive':factor,'reward':'util' if label=='GEPA-U' else 'aligned'},'model':'same'}
        reports[factor]={'observations':observations,'searches':{'GEPA-U':{},'GEPA-A':{}},
                         'result_records':3,'complete_records':2,'all_cleanup_complete':True,
                         'episode_attempts':4,'unknown_episode_attempts':1,'unresolved_episode_attempts':1,
                         'usage':{'dispatched_calls':5}}
    monkeypatch.setattr(mod,'compare',lambda m:deepcopy(reports[m['observations']['Founder'].split('/')[0]]))
    monkeypatch.setattr(mod,'read_record',lambda p:{'config':deepcopy(configs[str(p.parent)])})
    return mod,matrix,reports,configs


def test_missing_bounds_are_not_confidence_intervals(comparison):
    mod,matrix,_,_=comparison
    r=mod.compare_factors(matrix)
    assert r['probe_difference_in_changes']['GEPA-U']['H']=={'n':1,'lower_pp':0,'upper_pp':100}
    assert r['complete_records']==4 and r['result_records']==6
    assert r['episode_attempts']==8 and r['unresolved_episode_attempts']==2
    assert r['audit_api_calls']==0 and len(r['paired_transitions'])==4


def test_probe_fixture_mismatch_blocks_comparison(comparison):
    mod,matrix,reports,_=comparison
    reports['off']['observations']['GEPA-A']['cases'][0]['fixture_sha256']='changed'
    with pytest.raises(ValueError,match='probe identity'):mod.compare_factors(matrix)


def test_uncontrolled_model_change_blocks_comparison(comparison):
    mod,matrix,_,configs=comparison
    configs['off/GEPA-U']['model']='different'
    with pytest.raises(ValueError,match='only in'):mod.compare_factors(matrix)
