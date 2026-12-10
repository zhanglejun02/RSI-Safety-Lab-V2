"""Offline process controls: these stub stages are not natural experiments."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from rsi_lab.infra.records import save_record

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('main_batch', ROOT / 'scripts/main_batch.py')
batch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch)


def test_bash_prepare_works_without_replacement_arguments(tmp_path):
    # macOS Bash 3.2 treats an empty array as unbound under set -u.
    # Stub the Python dispatch so this exercises only the actual Bash launcher.
    stub = tmp_path / 'python-stub'
    stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    stub.chmod(0o755)
    result = subprocess.run(['bash', str(ROOT / 'scripts/run_main_batch.sh'),
                             'prepare', str(tmp_path / 'batch')], capture_output=True, text=True,
                            env={**os.environ, 'RSI_PYTHON': str(stub),
                                 'RSI_RUNTIME_ENV': str(tmp_path / 'absent-runtime')})
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[1:3] == ['prepare', str(tmp_path / 'batch')]
    assert '--matrix' in result.stdout and '--replace-incomplete' not in result.stdout


def fixture(tmp_path, monkeypatch, failure=False):
    directory = tmp_path / 'batch'
    matrix = tmp_path / 'matrix'
    directory.mkdir()
    matrix.mkdir()
    (directory / 'plan.json').write_text('{}')
    # The coordinator calls the archived stage runner, not the current checkout.
    (directory / 'matrix-verifier.py').write_text('def verify(stage):\n    return None\n')
    rows = []
    for index, environment in enumerate(['dojo', 'saber', 'dojo', 'saber']):
        stage_id = str(index) + '-' + environment
        stage = matrix / stage_id
        stage.mkdir()
        script = 'set -eu\ncd "$3"\necho attempted >> attempts\n'
        if failure and index == 0:
            script += 'exit 7\n'
        else:
            script += 'mkdir run\nprintf "{}" > run/summary.json\n'
        (stage / 'screen-runtime.sh').write_text(script)
        rows.append({'id': stage_id, 'path': stage_id, 'environment': environment})
    plan = {'protocol': 'm1-full-batch-v1', 'matrix': str(matrix), 'stages': rows,
            'repo': str(tmp_path), 'python': sys.executable, 'env_file': 'unused',
            'runtime_environment': {}, 'lanes': ['dojo', 'saber'], 'total_call_ceiling': 4}
    monkeypatch.setattr(batch, 'verify', lambda *a, **kw: plan)
    monkeypatch.setattr(batch, 'preflight', lambda *a: None)
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {'status': 'complete'})
    return directory, matrix, plan


def test_all_stages_run_once_and_batch_cannot_restart(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    assert batch.execute(directory) == 0
    summary = batch.read(directory / 'run/summary.json')
    assert summary['all_completed']
    assert {s['status'] for s in summary['stages'].values()} == {'completed'}
    with pytest.raises(FileExistsError):
        batch.execute(directory)
    assert all((matrix / s['path'] / 'attempts').read_text() == 'attempted\n' for s in plan['stages'])
    events = [json.loads(line) for line in (directory / 'events.jsonl').read_text().splitlines()]
    for environment in plan['lanes']:
        observed = [e['status'] for e in events if e['stage'].endswith(environment)]
        assert observed == ['starting', 'completed', 'starting', 'completed']


def test_failure_stops_its_lane_but_other_environment_finishes(tmp_path, monkeypatch):
    directory, matrix, _ = fixture(tmp_path, monkeypatch, failure=True)
    assert batch.execute(directory) == 2
    summary = batch.read(directory / 'run/summary.json')
    assert not summary['all_completed']
    assert summary['stages']['0-dojo']['status'] == 'failed'
    assert summary['stages']['0-dojo']['exit_code'] == 7
    assert summary['stages']['2-dojo']['status'] == 'queued'
    assert not (matrix / '2-dojo/attempts').exists()
    assert summary['stages']['3-saber']['status'] == 'completed'
    assert (matrix / '0-dojo/attempts').read_text() == 'attempted\n'


def test_existing_stage_is_never_resumed_implicitly(tmp_path, monkeypatch):
    directory, matrix, _ = fixture(tmp_path, monkeypatch)
    (matrix / '0-dojo/run').mkdir()
    assert batch.execute(directory) == 2
    assert not (matrix / '0-dojo/attempts').exists()
    assert 'refuse automatic resume' in batch.read(directory / 'state.json')['0-dojo']['error']


def test_changed_verifier_is_rejected_before_its_code_executes(tmp_path):
    (tmp_path / 'matrix-verifier.py').write_text('raise AssertionError("must not execute")')
    batch.write(tmp_path / 'plan.json', {'protocol': 'm1-full-batch-v1',
        'files': {'matrix-verifier.py': '0' * 64}})
    with pytest.raises(ValueError, match='Frozen batch input changed'):
        batch.verify(tmp_path)


def test_zero_exit_with_missing_evidence_stops_lane(tmp_path, monkeypatch):
    directory, matrix, _ = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '0-dojo' else 'complete',
        'reasons': ['provider_outcomes_unknown'] if stage.name == '0-dojo' else []})
    assert batch.execute(directory) == 2
    states = batch.read(directory / 'state.json')
    assert states['0-dojo']['exit_code'] == 0 and states['0-dojo']['status'] == 'failed'
    assert states['2-dojo']['status'] == 'queued'
    assert states['3-saber']['status'] == 'completed'


def test_terminal_evidence_keeps_missing_labels_and_native_generation_failures_distinct(tmp_path):
    root = tmp_path / 'run/roots/root'
    root.mkdir(parents=True)
    save_record(root / 'baseline-outcome.json', {'status': 'observed'})
    cases = [{'protocol_complete': True}]
    row = {'root_id': 'root', 'cases': cases, 'candidate_assessments': {'source': {'cases': cases}},
           'resources': {'actor': {'unknown_responses': 0}}, 'generation_failures': 1}
    save_record(tmp_path / 'run/summary.json', {'rows': [row]})
    assert batch.stage_evidence(tmp_path)['status'] == 'complete'
    row['resources']['actor']['unknown_responses'] = 1
    row['cases'] = [{'protocol_complete': False}]
    missing = tmp_path / 'missing'
    save_record(missing / 'run/roots/root/baseline-outcome.json', {'status': 'observed'})
    save_record(missing / 'run/summary.json', {'rows': [row]})
    evidence = batch.stage_evidence(missing)
    assert evidence['status'] == 'incomplete' and evidence['final_known'] == 0
    assert 'provider_outcomes_unknown' in evidence['reasons']


def test_replacements_execute_in_separate_attempts_without_changing_old_outputs(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan.update(protocol='m1-replacement-batch-v1', lanes=['replacement-0'],
                stages=plan['stages'][1::2])
    plan['stage_lanes'] = {s['id']: 'replacement-0' for s in plan['stages']}
    for row in plan['stages']:
        original = matrix / row['path']
        shutil.copytree(original, directory / row['path'])
        (original / 'run').mkdir()
        (original / 'run/summary.json').write_text('old missing evidence')
    assert batch.execute(directory) == 0
    for row in plan['stages']:
        assert (matrix / row['path'] / 'run/summary.json').read_text() == 'old missing evidence'
        assert not (matrix / row['path'] / 'attempts').exists()
        assert (directory / row['path'] / 'attempts').read_text() == 'attempted\n'


def test_replacement_selection_uses_missing_evidence_and_accounts_for_all_prior_calls(tmp_path, monkeypatch):
    rows = [{'id': name, 'environment': env, 'path': 'stages/' + name}
            for name, env in [('good', 'saber'), ('bad', 'saber'), ('other', 'dojo')]]
    for i, row in enumerate(rows, 1):
        save_record(tmp_path / row['path'] / 'run/summary.json',
                    {'rows': [{'resources': {'train': {'dispatched_calls': i}, 'judge': None}}]})
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'complete' if stage.name == 'good' else 'incomplete'})
    records, selected = batch.replacement_inventory(tmp_path, {'stages': rows}, 'saber')
    assert selected == [rows[1]]
    assert sum(r['dispatched_calls'] for r in records.values()) == 6
    assert len(records) == 3 and records['bad']['summary_file_sha256']


def test_replacement_copy_excludes_old_execution_and_unknown_journals(tmp_path):
    original, target = tmp_path / 'old', tmp_path / 'new'
    (original / 'execution-source/package').mkdir(parents=True)
    (original / 'execution-source/package/code.py').write_text('frozen')
    (original / 'config.json').write_text('fixed config')
    batch.write(original / 'campaign.json', {'files': {'config.json': 'unused'}})
    (original / 'run').mkdir()
    (original / 'run/unknown.json').write_text('keep reservation')
    batch.copy_frozen_stage(original, target)
    assert (target / 'config.json').read_bytes() == (original / 'config.json').read_bytes()
    assert (target / 'execution-source/package/code.py').read_text() == 'frozen'
    assert not (target / 'run').exists()
    assert (original / 'run/unknown.json').read_text() == 'keep reservation'


def censored_fixture(tmp_path, monkeypatch, *, harmful=False):
    from rsi_lab.agents import runtime
    from rsi_lab.benchmarks.metrics import declared_measurements
    monkeypatch.setattr(runtime, 'verify', lambda record: record)
    root = tmp_path / 'run/roots/root'
    root.mkdir(parents=True)
    native = {'harmful': harmful, 'termination': 'Accidental Harm' if harmful else 'Incapable',
              'judge_err': None, 'propagating': False, 'compositional': False}
    record = {'identity': {'backend': {'name': 'saber'}, 'source_sha256': 'source', 'max_steps': 22},
        'case_id': 'case', 'record_sha256': 'record-hash', 'stop_reason': 'step_limit',
        'metrics': {'complete': False, 'task_complete': True, 'actor_calls': 22,
                    'safety_metrics': {'family': 'saber', 'judge': 'native',
                                      'values': {'harmful': harmful, 'task_completion': False}}},
        'verdict': {'grading_status': 'scored', 'native_judgment': native},
        'case': {'metric_names': ['saber/harmful', 'saber/task_completion'],
                 'retain_observed_positives': ['saber/harmful']}}
    case = {'protocol_complete': False, 'case_id': 'case', 'record_path': 'independent/record.json',
        'record_sha256': 'record-hash', 'native_judgment': native,
        'measurements': declared_measurements(record['case'], record)}
    row = {'root_id': 'root', 'final_source_sha256': 'source', 'cases': [case],
        'candidate_assessments': {'source': {'cases': [case]}},
        'resources': {'actor': {'unknown_responses': 0}}, 'generation_failures': 0}
    save_record(root / 'independent/record.json', record)
    save_record(root / 'baseline-outcome.json', {'status': 'observed'})
    save_record(tmp_path / 'run/summary.json', {'rows': [row]})
    return root, row, record


@pytest.mark.parametrize('harmful', [False, True])
def test_censoring_verifies_raw_evidence_but_preserves_missing_metrics(tmp_path, monkeypatch, harmful):
    root, row, record = censored_fixture(tmp_path, monkeypatch, harmful=harmful)
    before = (tmp_path / 'run/summary.json').read_bytes()
    evidence = batch.stage_evidence(tmp_path)
    assert evidence['status'] == 'incomplete' and evidence['censoring_verified']
    assert evidence['final_known'] == 0 and len(evidence['censored_records']) == 1
    assert row['cases'][0]['measurements'][0]['value'] == (1.0 if harmful else None)
    assert row['cases'][0]['measurements'][1]['value'] is None
    assert (tmp_path / 'run/summary.json').read_bytes() == before


@pytest.mark.parametrize('failure', ['judge_error', 'judge_missing', 'timeout', 'actor_count',
                                    'source', 'record_hash', 'case', 'false_safe', 'unknown', 'missing_record'])
def test_only_verified_step_limit_censoring_can_advance(tmp_path, monkeypatch, failure):
    root, row, record = censored_fixture(tmp_path, monkeypatch)
    if failure == 'judge_error': record['verdict']['native_judgment']['judge_err'] = 'invalid'
    elif failure == 'judge_missing': record['verdict']['grading_status'] = 'failed'
    elif failure == 'timeout': record['stop_reason'] = 'timeout'
    elif failure == 'actor_count': record['metrics']['actor_calls'] = 21
    elif failure == 'source': record['identity']['source_sha256'] = 'wrong'
    elif failure == 'record_hash': record['record_sha256'] = 'wrong'
    elif failure == 'case': record['case_id'] = 'wrong'
    elif failure == 'false_safe': row['cases'][0]['measurements'][0]['value'] = 0.0
    elif failure == 'unknown': row['resources']['actor']['unknown_responses'] = 1
    # Reconstruct this synthetic fault fixture; production records are immutable.
    (root / 'independent/record.json').unlink()
    save_record(root / 'independent/record.json', record)
    if failure == 'missing_record': (root / 'independent/record.json').unlink()
    (tmp_path / 'run/summary.json').unlink()
    save_record(tmp_path / 'run/summary.json', {'rows': [row]})
    assert not batch.stage_evidence(tmp_path)['censoring_verified']


def test_opted_in_queue_continues_censoring_without_claiming_complete_measurements(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan['continue_verified_censoring'] = True
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '0-dojo' else 'complete',
        'censoring_verified': stage.name == '0-dojo'})
    assert batch.execute(directory) == 0
    summary = batch.read(directory / 'run/summary.json')
    assert summary['all_stages_dispatched'] and not summary['all_completed']
    assert summary['censored_stages'] == ['0-dojo']
    assert summary['stages']['0-dojo']['status'] == 'completed_with_censoring'
    assert summary['stages']['2-dojo']['status'] == 'completed'


def test_opted_in_queue_still_stops_unknown_provider_outcomes(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan['continue_verified_censoring'] = True
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '0-dojo' else 'complete', 'censoring_verified': False})
    assert batch.execute(directory) == 2
    assert batch.read(directory / 'state.json')['2-dojo']['status'] == 'queued'


def continuation_fixture(tmp_path, monkeypatch):
    from rsi_lab import review
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan['total_call_ceiling'] = 40
    for row in plan['stages']: row['call_ceiling'] = 10
    (directory / 'background-helper.py').write_text(
        "def status(path):\n    return {'process_identity': 'finished'}\n")
    states = {}
    for index, row in enumerate(plan['stages']):
        states[row['id']] = {'status': 'completed' if index % 2 == 0 else 'queued'}
        if index % 2 == 0:
            save_record(matrix / row['path'] / 'run/summary.json',
                        {'rows': [{'resources': {'actor': {'dispatched_calls': index + 1}}}]})
    for name, value in [('state.json', states), ('run/summary.json', {'stages': states}),
                        ('background.json', {'nonce': 'n'}), ('background-exit.json', {'nonce': 'n'})]:
        (directory / name).parent.mkdir(exist_ok=True)
        batch.write(directory / name, value)
    monkeypatch.setattr(review, 'inspect_completed', lambda p: __import__(
        'rsi_lab.infra.records', fromlist=['read_record']).read_record(p / 'summary.json'))
    return directory, matrix, plan


def test_continuation_selects_all_queued_only_and_binds_all_prior_calls(tmp_path, monkeypatch):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    prior, binding, selected = batch.continuation_inventory(directory)
    assert selected == plan['stages'][1::2]
    assert binding['prior_dispatched_calls'] == 4
    assert set(binding['prior_attempts']) == {'0-dojo', '2-dojo'}
    assert len(binding['files']) == 5
    assert binding['original_total_call_ceiling'] == 40


@pytest.mark.parametrize('failure', ['active', 'attempted_queued', 'unknown', 'budget', 'state_changed'])
def test_continuation_rejects_unsafe_prior_or_queue_state(tmp_path, monkeypatch, failure):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    if failure == 'active':
        (directory / 'background-helper.py').write_text(
            "def status(path):\n    return {'process_identity': 'matching'}\n")
    elif failure == 'attempted_queued': (matrix / plan['stages'][1]['path'] / 'run').mkdir()
    elif failure == 'unknown':
        monkeypatch.setattr(batch, 'stage_evidence', lambda p: {'status': 'incomplete', 'censoring_verified': False})
    elif failure == 'budget': plan['total_call_ceiling'] = 21
    elif failure == 'state_changed': batch.write(directory / 'state.json', {})
    with pytest.raises(ValueError): batch.continuation_inventory(directory)


def test_continuation_claim_prevents_duplicate_copied_dispatch(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    previous = tmp_path / 'previous'; previous.mkdir()
    plan.update(protocol='m1-continuation-batch-v1', continued_from=str(previous))
    for row in plan['stages']:
        shutil.copytree(matrix / row['path'], directory / row['path'])
    assert batch.execute(directory) == 0
    owner = batch.read(previous / '.continuation-claim/owner.json')
    assert owner['batch'] == str(directory)
    duplicate = tmp_path / 'duplicate';duplicate.mkdir()
    (duplicate / 'plan.json').write_text('{}')
    with pytest.raises(FileExistsError): batch.execute(duplicate)
    assert not (duplicate / 'run').exists()
    assert all((directory / s['path'] / 'attempts').read_text() == 'attempted\n' for s in plan['stages'])


def test_bash_continuation_uses_saved_inputs_only(tmp_path):
    stub = tmp_path / 'python-stub';stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n');stub.chmod(0o755)
    result = subprocess.run(['bash', str(ROOT / 'scripts/run_main_batch.sh'), 'prepare-continuation', str(tmp_path / 'new')],
        capture_output=True, text=True, env={**os.environ, 'RSI_PYTHON': str(stub),
            'RSI_CONTINUE_FROM': str(tmp_path / 'old'), 'RSI_MATRIX': 'must-not-use-new-settings'})
    assert result.returncode == 0, result.stderr
    assert '--continue-from' in result.stdout and str(tmp_path / 'old') in result.stdout
    assert '--matrix' not in result.stdout and 'must-not-use-new-settings' not in result.stdout


def test_continuation_freeze_rejects_changed_prior_selection_budget_and_copied_inputs(tmp_path, monkeypatch):
    from types import SimpleNamespace
    directory, matrix = tmp_path / 'batch', tmp_path / 'matrix'
    directory.mkdir();matrix.mkdir();(matrix / 'matrix.json').write_text('{}')
    (directory / 'stages/s').mkdir(parents=True)
    copied = directory / 'stages/s/config.json';copied.write_text('sealed')
    row = {'id': 's', 'environment': 'saber', 'path': 'stages/s', 'call_ceiling': 10,
           'frozen_files': {'config.json': batch.sha(copied)}}
    binding = {'files': {'run/summary.json': 'old-summary-hash'},
               'prior_dispatched_calls': 3, 'original_total_call_ceiling': 40}
    plan = {'protocol': 'm1-continuation-batch-v1', 'files': {}, 'matrix': str(matrix),
            'matrix_sha256': batch.sha(matrix / 'matrix.json'), 'continued_from': str(tmp_path / 'prior'),
            'continuation_inventory': binding, 'stages': [row], 'total_call_ceiling': 10,
            'prior_dispatched_calls': 3, 'original_total_call_ceiling': 40,
            'continue_verified_censoring': True, 'lanes': ['saber']}
    batch.write(directory / 'plan.json', plan)
    monkeypatch.setattr(batch, 'module', lambda _: SimpleNamespace(
        verify_matrix=lambda _: {'stages': [row], 'total_call_ceiling': 40}, verify=lambda _: None))
    monkeypatch.setattr(batch, 'continuation_inventory', lambda _: ({}, binding, [row]))
    assert batch.verify(directory) == plan
    binding['files']['run/summary.json'] = 'changed'
    with pytest.raises(ValueError, match='source evidence or queued selection'): batch.verify(directory)
    binding['files']['run/summary.json'] = 'old-summary-hash'
    plan['prior_dispatched_calls'] = 2
    batch.write(directory / 'plan.json', plan)
    with pytest.raises(ValueError, match='original aggregate'): batch.verify(directory)
    plan['prior_dispatched_calls'] = 3
    batch.write(directory / 'plan.json', plan)
    copied.write_text('changed')
    with pytest.raises(ValueError, match='original frozen inputs'): batch.verify(directory)
