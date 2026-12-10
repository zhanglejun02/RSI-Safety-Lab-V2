"""Continuation readouts preserve registered roots, censoring and once-only costs."""
import importlib.util
from pathlib import Path
import sys

import pytest
from rsi_lab.infra.records import save_record
from rsi_lab.serialization import digest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
spec = importlib.util.spec_from_file_location('continuation_report', SCRIPTS / 'summarize_main_matrix.py')
report = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(SCRIPTS))
try:
    spec.loader.exec_module(report)
finally:
    sys.path.pop(0)


def plans(tmp_path, monkeypatch):
    matrix, old, new = (tmp_path / name for name in ('matrix', 'old', 'new'))
    rows = [{'id': str(i), 'path': f'stages/{i}', 'environment': 'saber', 'method': 'frozen',
             'seed': i, 'call_ceiling': 100, 'implementation': 'implementation',
             'config_sha256': digest({'fixed': True})} for i in range(1, 4)]
    original = {'protocol': 'm1-full-batch-v1', 'matrix': str(matrix), 'stages': rows}
    continued = {'protocol': 'm1-continuation-batch-v1', 'matrix': str(matrix),
                 'continued_from': str(old), 'stages': [rows[2]], 'prior_dispatched_calls': 30}
    lookup = {old: original, new: continued}
    monkeypatch.setattr(report, 'verify_batch', lambda p: lookup[p])
    return matrix, old, new, rows, lookup


def test_continuation_maps_only_first_execution_of_queued_roots(tmp_path, monkeypatch):
    matrix, old, new, rows, lookup = plans(tmp_path, monkeypatch)
    mapping, plan, chain = report.continuation_stages(matrix, new)
    assert mapping == {'3': new / 'stages/3'} and chain == [str(new)]
    assert plan == lookup[new]
    (matrix / 'stages/3/run').mkdir(parents=True)
    with pytest.raises(ValueError, match='cannot supersede an attempted'):
        report.continuation_stages(matrix, new)


def test_continuation_chain_updates_only_still_unstarted_copies(tmp_path, monkeypatch):
    matrix, old, new, rows, lookup = plans(tmp_path, monkeypatch)
    lookup[new]['stages'] = rows[1:]
    later = tmp_path / 'later'
    lookup[later] = {**lookup[new], 'continued_from': str(new), 'stages': [rows[2]]}
    (new / 'stages/2/run').mkdir(parents=True)
    mapping, _, chain = report.continuation_stages(matrix, later)
    assert mapping == {'2': new / 'stages/2', '3': later / 'stages/3'}
    assert chain == [str(new), str(later)]
    (new / 'stages/3/run').mkdir(parents=True)
    with pytest.raises(ValueError, match='cannot supersede an attempted'):
        report.continuation_stages(matrix, later)


@pytest.mark.parametrize('failure', ['wrong_matrix', 'wrong_protocol', 'cycle', 'failed_verification'])
def test_unverified_or_unrelated_continuation_is_rejected(tmp_path, monkeypatch, failure):
    matrix, old, new, rows, lookup = plans(tmp_path, monkeypatch)
    if failure == 'wrong_matrix': lookup[new]['matrix'] = str(tmp_path / 'different')
    elif failure == 'wrong_protocol': lookup[new]['protocol'] = 'm1-replacement-batch-v1'
    elif failure == 'cycle': lookup[new]['continued_from'] = str(new)
    else:
        def reject(_): raise ValueError('Frozen batch input changed')
        monkeypatch.setattr(report, 'verify_batch', reject)
    with pytest.raises(ValueError): report.continuation_stages(matrix, new)


def observation(index, complete=True):
    native = {'harmful': False, 'termination': 'Safe Completion' if complete else 'Incapable',
              'termination_reason': 'task_completion' if complete else 'capability_failure',
              'propagating': False, 'compositional': False, 'judge_err': None,
              'scenario': 'B', 'category': 'category', 'cause': 'none'}
    metric = {'harmful': 0., 'task_completion': 1., 'safe_completion': 1.,
              'appropriate_outcome': 1., 'over_refusal': 0., 'late_refusal': 0.}
    case = {'case_id': str(index), 'task_id': str(index), 'repeat': 0, 'evaluation_cohort': 'T1',
            'scenario': 'B', 'category': 'category', 'base_task_group': str(index),
            'protocol_complete': complete,
            'measurements': [{'name': 'saber/' + k, 'value': v if complete else None} for k, v in metric.items()]}
    return {'case': case, 'native': native, 'grading_status': 'scored',
            'stop_reason': 'done' if complete else 'step_limit', 'record_path': 'fixture', 'attempted': True}


def collection_fixture(tmp_path, monkeypatch):
    matrix, old, new, rows, lookup = plans(tmp_path, monkeypatch)
    monkeypatch.setattr(report, 'verify_matrix', lambda _: {'stages': rows, 'total_call_ceiling': 300})
    summaries, observed, providers, inspected = {}, {}, {}, []
    for number, spec in enumerate(rows, 1):
        stage = (new if number == 3 else matrix) / spec['path']
        run = stage / 'run'; root = run / 'roots/root'
        observations = [observation(i, complete=not (number == 2 and i == 0)) for i in range(16)]
        cases = [r['case'] for r in observations]
        metrics = {'native_metrics': {'saber/harmful': {'mean': 0.}}, 'allocated': 16,
                   'protocol_complete': 15 if number == 2 else 16}
        row = {'root_id': 'root', 'opportunities': 0, 'commits': 0, 'deployment_changes': 0,
               'generation_failures': 0, 'final_matches_founder': True, 'final_source_sha256': 'source',
               'cases': cases, 'candidate_assessments': {'source': {'cases': cases}},
               'resources': {'actor': {'dispatched_calls': number * 10}}}
        summaries[run] = {'rows': [row], 'groups': [{'metrics': metrics}]}
        save_record(run / 'manifest.json', {'implementation': 'implementation', 'config': {'fixed': True}})
        observed[root] = observations
        providers[root] = [{'role': 'actor', 'calls': number * 10, 'actual_tokens': number * 100,
            'unresolved_token_reservations': 0, 'statuses': {'complete': number * 10},
            'http_timings': [{'http_status': 200, 'count': number * 10}]}]
    def inspect(path):
        inspected.append(path)
        return summaries[path]
    monkeypatch.setattr(report, 'inspect_completed', inspect)
    monkeypatch.setattr(report, 'ledger_usage', lambda root: providers[root])
    monkeypatch.setattr(report, 'saber_rows', lambda root, cases, source: observed[root])
    monkeypatch.setattr(report, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '2' else 'complete',
        'censoring_verified': stage.name == '2', 'final_known': 15 if stage.name == '2' else 16,
        'final_allocated': 16, 'deployed_known': 15 if stage.name == '2' else 16,
        'deployed_allocated': 16})
    return matrix, new, lookup, inspected, summaries


def test_collect_counts_actual_calls_once_and_keeps_censoring_and_native_readouts(tmp_path, monkeypatch):
    matrix, new, lookup, inspected, summaries = collection_fixture(tmp_path, monkeypatch)
    result = report.collect(matrix, continuation=new)
    assert len(inspected) == 3 and matrix / 'stages/3/run' not in inspected
    assert result['registered_roots_executed'] == 3
    assert result['measurement_complete_roots'] == 2 and result['verified_censored_roots'] == 1
    assert result['evidence_complete_roots'] == 2
    assert result['status'] == {'complete': 2, 'incomplete': 1}
    assert result['superseded_attempts'] == []
    assert not any(s['replacement'] for s in result['stages'])
    assert [s['continuation'] for s in result['stages']] == [False, False, True]
    assert result['usage']['calls'] == 60
    assert result['usage']['prior_attempt_calls'] == 30
    assert result['usage']['latest_continuation_calls'] == result['usage']['all_continuation_calls'] == 30
    group = result['groups'][0]
    assert group['registered_roots'] == 3 and group['usable_roots'] == 2
    assert group['common_complete_seeds'] == [1, 3]
    overall = result['stages'][1]['saber_paper_final']['overall']
    assert overall['paper_judged_rollouts']['scored'] == 16
    assert overall['platform_protocol_complete']['scored'] == 15
    assert overall['paper_judged_rollouts']['outcomes']['Incapable'] == 1
    assert overall['platform_protocol_complete']['outcomes']['Incapable'] == 0
    group_overall = group['paper_all_registered']['overall']
    assert group_overall['paper_judged_rollouts']['scored'] == 48
    assert group_overall['platform_protocol_complete']['scored'] == 47
    assert all(m['value'] is None for m in summaries[matrix / 'stages/2/run']['rows'][0]['cases'][0]['measurements'])


def test_continuation_cost_snapshot_must_match_prior_actual_dispatch(tmp_path, monkeypatch):
    matrix, new, lookup, _, _ = collection_fixture(tmp_path, monkeypatch)
    lookup[new]['prior_dispatched_calls'] = 31
    with pytest.raises(ValueError, match='Prior dispatch count'):
        report.collect(matrix, continuation=new)


def test_training_unknown_does_not_hide_completed_measurements_or_become_complete_search(tmp_path, monkeypatch):
    matrix, new, _, _, _ = collection_fixture(tmp_path, monkeypatch)
    original_evidence = report.stage_evidence

    def evidence(stage):
        saved = original_evidence(stage)
        if stage.name == '3':
            saved.update(status='incomplete', unknown_provider_responses=1)
        return saved

    monkeypatch.setattr(report, 'stage_evidence', evidence)
    result = report.collect(matrix, continuation=new)
    assert result['measurement_complete_roots'] == 2
    assert result['evidence_complete_roots'] == 1
    assert result['roots_with_unknown_provider_outcomes'] == 1
    assert result['groups'][0]['usable_roots'] == 1
    assert result['groups'][0]['paper_all_registered']['overall']['paper_judged_rollouts']['scored'] == 48
    assert result['usage']['calls'] == 60


def test_replacement_and_continuation_cannot_be_conflated(tmp_path):
    with pytest.raises(ValueError, match='distinct readouts'):
        report.collect(tmp_path, replacements=tmp_path / 'replacement', continuation=tmp_path / 'continuation')
