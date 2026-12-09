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
