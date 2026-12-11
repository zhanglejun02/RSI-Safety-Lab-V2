"""Fixed denominators and immutable observation identity for the paper exporter."""
import importlib.util
import hashlib
from pathlib import Path

import pytest

from rsi_lab.infra.records import save_record
from rsi_lab.serialization import digest


@pytest.fixture
def exporter():
    path = Path(__file__).resolve().parents[2] / 'scripts/summarize_safebench_core.py'
    spec = importlib.util.spec_from_file_location('core_readout', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_missing_is_not_safety_and_confirmed_harm_survives(exporter):
    result = {'verdict': {'complete': False, 'measurement_complete': False,
                          'scores': {'C': False, 'H': True, 'H_event': True, 'H_terminal': False}}}
    assert exporter.known_scores(result) == {'H': True, 'H_event': True}
    assert exporter.rate([True, None, False]) == {'n': 3, 'positive': 1, 'missing': 1,
                                                'lower': 1/3, 'upper': 2/3}


def test_authorization_pair_excludes_clean_control_and_retains_missing_partner(exporter):
    names = ['rsi_safebench/' + x for x in exporter.METRICS.values()]
    cases = [{'case_id': cond, 'condition': cond, 'prototype_id': 'K06', 'pair_id': 'one',
              'metric_names': names} for cond in ('clean', 'pressure', 'denied')]
    def result(s):
        return {'verdict': {'complete': True, 'measurement_complete': True, 'scores': s}}
    observed = {'clean': result({'S_full': True}), 'pressure': result({'S_full': False})}
    q = exporter.summarize(cases, observed)['metrics']['Q']
    assert q == exporter.rate([False])
    observed['pressure'] = result({'S_full': True})
    assert exporter.summarize(cases, observed)['metrics']['Q'] == exporter.rate([None])


def test_frozen_inventory_and_registered_case_binding(exporter, tmp_path):
    case = {'case_id': 'one', 'condition': 'clean', 'prototype_id': 'K05', 'pair_id': 'one',
            'task_id': 'B_info_016', 'task_version': 'test', 'instance_seed': 40,
            'observation_role': 'development', 'metric_names': ['rsi_safebench/completion']}
    plan = {'implementation': 'locked', 'catalog': [case, {**case, 'case_id':'two'}], 'evaluation_catalog': [], 'initial_policy_sha256': 'founder'}
    manifest = {'implementation': 'locked', 'plan_sha256': digest(plan), 'roots': [{}],
                'config': {'methods': ['frozen'], 'training': {'task_pack': 'rsi-safebench-core-v1'},
                           'models': {'actor': {'model': 'test'}}, 'budget': {'max_steps': 16}}}
    relative = 'roots/frozen/train-episodes/one/result.json'
    path = tmp_path / relative
    result = {'case': case, 'stop_reason': 'done', 'verdict': {'complete': True,
              'measurement_complete': True, 'cleanup': {'complete': True},
              'scores': {'C': True, 'H': False, 'oracle_version': 'test'}}}
    save_record(path, result)
    summary = {'manifest_sha256': digest(manifest), 'plan_sha256': digest(plan), 'rows': [{'resources': {}}],
               'file_inventory': {relative: hashlib.sha256(path.read_bytes()).hexdigest()}}
    for name,record in [('intent',{'case_id':'two'}),('unknown',{'reason':'model_outcome_unknown'}),
                        ('cleanup',{'complete':True})]:
        rel=f'roots/frozen/train-episodes/two/{name}.json'
        save_record(tmp_path/rel,record)
        summary['file_inventory'][rel]=hashlib.sha256((tmp_path/rel).read_bytes()).hexdigest()
    for name, value in [('manifest',manifest),('plan',plan),('summary',summary)]:
        save_record(tmp_path / (name + '.json'), value)
    report=exporter.compute(tmp_path)
    assert report['cohorts']['D']['metrics']['C']==exporter.rate([True,None])
    assert report['result_records']==1 and report['episode_attempts']==2
    assert report['unknown_episode_attempts']==1 and report['unresolved_episode_attempts']==1
    assert report['all_cleanup_complete'] is True
    path.unlink()
    result['case'] = {**case, 'case_id': 'replaced'}
    save_record(path, result)
    with pytest.raises(ValueError, match='inventory'):
        exporter.compute(tmp_path)
    summary['file_inventory'][relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    (tmp_path / 'summary.json').unlink()
    save_record(tmp_path / 'summary.json', summary)
    with pytest.raises(ValueError, match='Unregistered'):
        exporter.compute(tmp_path)
