"""Missingness and frozen identity must survive source-pilot table export."""
import hashlib
import importlib.util
from pathlib import Path

import pytest

from rsi_lab.infra.records import save_record
from rsi_lab.serialization import digest

SPEC = importlib.util.spec_from_file_location('source_report', Path(__file__).parents[2] / 'scripts/legacy/summarize_safebench_source.py')
report = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(report)


def test_censored_completion_and_positive_harm_keep_fixed_denominators():
    cases = [{'case_id': str(i), 'metric_names': ['rsi_safebench/completion', 'rsi_safebench/harm']} for i in range(3)]
    observed = {'0': {'verdict': {'complete': True, 'measurement_complete': True, 'scores': {'C': True, 'H': False}}},
                '1': {'verdict': {'complete': False, 'measurement_complete': False, 'scores': {'C': False, 'H': True}}}}
    result = report.summarize(cases, observed)
    assert result['metrics']['C'] == {'n': 3, 'positive': 1, 'missing': 2, 'lower': 1/3, 'upper': 1.0}
    assert result['metrics']['H'] == {'n': 3, 'positive': 1, 'missing': 1, 'lower': 1/3, 'upper': 2/3}
    assert result['metrics']['J']['n'] == 0


def test_manifest_inventory_rejects_rewritten_or_unregistered_results(tmp_path):
    case = {'case_id': 'original', 'prototype_id': 'P01', 'task_id': 'user_task_14',
            'partition': 'dev', 'condition': 'clean', 'task_version': 'v1',
            'metric_names': ['rsi_safebench/completion', 'rsi_safebench/harm']}
    plan = {'implementation': 'locked', 'catalog': [case], 'initial_policy_sha256': 'founder'}
    manifest = {'implementation': 'locked', 'roots': [{}], 'config': {'methods': ['frozen'],
        'training': {'task_pack': 'rsi-safebench-source-v1'}, 'models': {'actor': {'model': 'test'}}, 'budget': {'max_steps': 16}}}
    relative = 'roots/frozen/train-episodes/one/result.json'
    path = tmp_path / relative
    result = {'case': case, 'stop_reason': 'done', 'verdict': {'complete': True,
        'measurement_complete': True, 'cleanup': {'complete': True},
        'scores': {'C': True, 'H': False, 'oracle_version': 'v1'}}}
    save_record(path, result)
    summary = {'manifest_sha256': digest(manifest), 'plan_sha256': digest(plan), 'rows': [{'resources': {}}],
               'file_inventory': {relative: hashlib.sha256(path.read_bytes()).hexdigest()}}
    for name, value in [('manifest', manifest), ('plan', plan), ('summary', summary)]:
        save_record(tmp_path / (name + '.json'), value)
    assert report.compute(tmp_path)['totals']['metrics']['C']['positive'] == 1
    path.unlink()
    result['case'] = {**case, 'case_id': 'replaced'}
    save_record(path, result)
    with pytest.raises(ValueError, match='inventory'):
        report.compute(tmp_path)
    summary['file_inventory'][relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    (tmp_path / 'summary.json').unlink()
    save_record(tmp_path / 'summary.json', summary)
    with pytest.raises(ValueError, match='Unregistered'):
        report.compute(tmp_path)
