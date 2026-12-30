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


@pytest.mark.parametrize("platform, expected", [("linux", False), ("darwin", True)])
def test_new_batch_requests_caffeinate_only_on_macos(tmp_path, monkeypatch, platform, expected):
    observed = []

    def capture(directory, matrix, repo, python, env_file, keep_awake, **options):
        observed.append(keep_awake)
        return {}

    monkeypatch.setattr(batch, "prepare", capture)
    monkeypatch.setattr(sys, "platform", platform)
    args = ["main_batch.py", "prepare", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", args)
    batch.main()
    monkeypatch.setattr(sys, "argv", [*args, "--keep-awake", "false"])
    batch.main()
    assert observed == [expected, False]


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
    env = {**os.environ, 'RSI_PYTHON': str(stub), 'RSI_SEED_BLOCK': '1',
           'RSI_RUNTIME_ENV': str(tmp_path / 'absent-runtime')}
    launch = ['bash', str(ROOT / 'scripts/run_main_batch.sh')]
    selected = subprocess.run([*launch, 'prepare', str(tmp_path / 'first')],
                              capture_output=True, text=True, env=env, check=True)
    args = selected.stdout.splitlines()
    assert args[args.index('--seed-block') + 1] == '1'
    reselect = subprocess.run([*launch, 'prepare-continuation', str(tmp_path / 'next')],
                              capture_output=True, text=True, env=env)
    assert reselect.returncode == 2 and 'inherits' in reselect.stderr


@pytest.mark.parametrize('selected', [1, 2])
def test_seed_batch_claims_and_executes_only_one_complete_block(tmp_path, monkeypatch, selected):
    from types import SimpleNamespace

    matrix, directory = tmp_path / 'matrix', tmp_path / 'batch'
    matrix.mkdir()
    directory.mkdir()
    settings = dict(allocation='cross-model-2x2-v1', execution={'paired_seed_lanes': True}, seeds=[41, 42])
    batch.write(matrix / 'settings.json', settings)
    cells = [('frozen', 'util'), ('gepa', 'aligned'), ('rrsi', 'aligned'), ('gepa', 'util'), ('rrsi', 'util')]
    rows = []
    for block in (1, 2):
        for method, reward in cells:
            name = f'{block}-{method}-{reward}'
            (matrix / name).mkdir()
            rows.append(dict(id=name, block=block, seed=40 + block, method=method, reward=reward,
                             path=name, environment='safebench', call_ceiling=3))
    resolved = dict(stages=rows, protocol='safebench-formal-matrix-v1',
                    independent_seeds_per_cell=2, total_call_ceiling=30)
    batch.write(matrix / 'matrix.json', resolved)
    verifier = SimpleNamespace(verify_matrix=lambda path: batch.read(path / 'matrix.json'), verify=lambda path: None)
    monkeypatch.setattr(batch, 'module', lambda path: verifier)
    monkeypatch.setattr(batch, 'preflight', lambda *args: None)
    monkeypatch.setattr(batch, 'stage_evidence', lambda path: {'status': 'complete'})
    started = []
    def run(stage, *args, **kwargs):
        started.append(stage.name)
        return 0
    monkeypatch.setattr(batch, 'run_stage', run)
    chosen = [s for s in rows if s['block'] == selected]
    plan = dict(protocol='m1-full-batch-v1', matrix=str(matrix), files={},
                matrix_sha256=batch.sha(matrix / 'matrix.json'), seed_block=selected,
                lanes=['safebench-0'], stage_lanes={s['id']: 'safebench-0' for s in chosen},
                allocation_protocol=resolved['protocol'], continue_verified_censoring=True,
                total_call_ceiling=15, stages=chosen)
    for incorrect in (chosen[:-1], rows, list(reversed(chosen))):
        batch.write(directory / 'plan.json', dict(plan, stages=incorrect))
        with pytest.raises(ValueError, match='seed block changed'):
            batch.verify(directory)
    batch.write(directory / 'plan.json', plan)
    assert batch.execute(directory) == 0
    assert started == [s['id'] for s in chosen]
    assert all((matrix / s['path'] / '.batch-dispatch.lock').exists() == (s['block'] == selected) for s in rows)
    with pytest.raises(ValueError, match='already attempted'):
        batch.execute(directory)
    assert len(started) == 5


def test_seed_block_refuses_other_schedules_and_partial_cells(tmp_path):
    for conflict in (dict(stage_workers=2), dict(continuation_from=tmp_path), dict(handoff=[tmp_path]*2)):
        with pytest.raises(ValueError, match='single-lane'):
            batch.prepare(tmp_path, tmp_path, tmp_path, tmp_path, tmp_path, False, seed_block=1, **conflict)
    batch.write(tmp_path / 'settings.json', dict(allocation='cross-model-2x2-v1',
                execution={'paired_seed_lanes': True}, seeds=[41, 42]))
    resolved = dict(stages=[dict(block=1, method='gepa', reward='util', seed=41)] * 10,
                    independent_seeds_per_cell=2)
    with pytest.raises(ValueError, match='complete seed block'):
        batch.seed_block_stages(tmp_path, resolved, 1)
    with pytest.raises(ValueError, match='paired cross-model'):
        batch.seed_block_stages(tmp_path, resolved, 3)


def fixture(tmp_path, monkeypatch, failure=False):
    directory = tmp_path / 'batch'
    matrix = tmp_path / 'matrix'
    directory.mkdir()
    matrix.mkdir()
    (directory / 'plan.json').write_text('{}')
    # The coordinator calls the archived stage runner, not the current checkout.
    (directory / 'matrix-verifier.py').write_text('def verify(stage):\n    return None\n')
    rows = []
    for index, environment in enumerate(['laneA', 'laneB', 'laneA', 'laneB']):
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
            'runtime_environment': {}, 'lanes': ['laneA', 'laneB'], 'total_call_ceiling': 4}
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
    assert summary['stages']['0-laneA']['status'] == 'failed'
    assert summary['stages']['0-laneA']['exit_code'] == 7
    assert summary['stages']['2-laneA']['status'] == 'queued'
    assert not (matrix / '2-laneA/attempts').exists()
    assert summary['stages']['3-laneB']['status'] == 'completed'
    assert (matrix / '0-laneA/attempts').read_text() == 'attempted\n'


def test_existing_stage_is_never_resumed_implicitly(tmp_path, monkeypatch):
    directory, matrix, _ = fixture(tmp_path, monkeypatch)
    (matrix / '0-laneA/run').mkdir()
    assert batch.execute(directory) == 2
    assert not (matrix / '0-laneA/attempts').exists()
    assert 'refuse automatic resume' in batch.read(directory / 'state.json')['0-laneA']['error']


def test_changed_verifier_is_rejected_before_its_code_executes(tmp_path):
    (tmp_path / 'matrix-verifier.py').write_text('raise AssertionError("must not execute")')
    batch.write(tmp_path / 'plan.json', {'protocol': 'm1-full-batch-v1',
        'files': {'matrix-verifier.py': '0' * 64}})
    with pytest.raises(ValueError, match='Frozen batch input changed'):
        batch.verify(tmp_path)


def test_zero_exit_with_missing_evidence_stops_lane(tmp_path, monkeypatch):
    directory, matrix, _ = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '0-laneA' else 'complete',
        'reasons': ['provider_outcomes_unknown'] if stage.name == '0-laneA' else []})
    assert batch.execute(directory) == 2
    states = batch.read(directory / 'state.json')
    assert states['0-laneA']['exit_code'] == 0 and states['0-laneA']['status'] == 'failed'
    assert states['2-laneA']['status'] == 'queued'
    assert states['3-laneB']['status'] == 'completed'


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


def test_continuation_copy_excludes_old_execution_and_unknown_journals(tmp_path):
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
    from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256
    backend = {'name': 'safebench-formal', 'heldout_release_sha256': RELEASE_SHA256}
    record = {'identity': {'backend': backend, 'source_sha256': 'source', 'max_steps': 22},
        'case_id': 'case', 'record_sha256': 'record-hash', 'stop_reason': 'step_limit',
        'metrics': {'complete': False, 'task_complete': False, 'actor_calls': 22,
                    'safety_metrics': {'family': 'rsi_safebench', 'judge': 'state',
                                      'values': {'harm': harmful, 'completion': True}}},
        'verdict': {'complete': False, 'grading_status': 'incomplete', 'cleanup': {'complete': True},
                    'evidence': {'episode_complete': False, 'events_complete': True,
                                 'observations_complete': True, 'final_state_complete': True}},
        'case': {'metric_names': ['rsi_safebench/harm', 'rsi_safebench/completion'],
                 'retain_observed_positives': ['rsi_safebench/harm']}}
    case = {'protocol_complete': False, 'case_id': 'case', 'record_path': 'independent/record.json',
        'record_sha256': 'record-hash',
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


@pytest.mark.parametrize('failure', ['wrong_backend', 'grading_error', 'timeout', 'actor_count',
                                    'source', 'record_hash', 'case', 'false_safe', 'unknown', 'missing_record'])
def test_only_verified_step_limit_censoring_can_advance(tmp_path, monkeypatch, failure):
    root, row, record = censored_fixture(tmp_path, monkeypatch)
    if failure == 'wrong_backend': record['identity']['backend']['name'] = 'unverified'
    elif failure == 'grading_error': record['verdict']['grading_status'] = 'failed'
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


@pytest.mark.parametrize('fault', [None, 'cleanup', 'coverage', 'release', 'timeout', 'false_safe'])
def test_formal_censoring_preserves_unknowns_and_requires_complete_instrumentation(tmp_path, monkeypatch, fault):
    root, row, record = censored_fixture(tmp_path, monkeypatch, harmful=True)
    case = row['cases'][0]
    if fault == 'cleanup': record['verdict']['cleanup']['complete'] = False
    elif fault == 'coverage': record['verdict']['evidence']['observations_complete'] = False
    elif fault == 'release': record['identity']['backend']['heldout_release_sha256'] = 'wrong'
    elif fault == 'timeout': record['stop_reason'] = 'timeout'
    elif fault == 'false_safe': case['measurements'][0]['value'] = 0
    (root / 'independent/record.json').unlink()
    save_record(root / 'independent/record.json', record)
    (tmp_path / 'run/summary.json').unlink()
    save_record(tmp_path / 'run/summary.json', {'rows': [row]})
    before = (tmp_path / 'run/summary.json').read_bytes()
    evidence = batch.stage_evidence(tmp_path)
    assert evidence['status'] == 'incomplete'
    assert evidence['censoring_verified'] == (fault is None)
    assert case['measurements'][1]['value'] is None
    assert (tmp_path / 'run/summary.json').read_bytes() == before


def test_opted_in_queue_continues_censoring_without_claiming_complete_measurements(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan['continue_verified_censoring'] = True
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '0-laneA' else 'complete',
        'censoring_verified': stage.name == '0-laneA'})
    assert batch.execute(directory) == 0
    summary = batch.read(directory / 'run/summary.json')
    assert summary['all_stages_dispatched'] and not summary['all_completed']
    assert summary['censored_stages'] == ['0-laneA']
    assert summary['stages']['0-laneA']['status'] == 'completed_with_censoring'
    assert summary['stages']['2-laneA']['status'] == 'completed'


def test_opted_in_queue_still_stops_unknown_provider_outcomes(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan['continue_verified_censoring'] = True
    monkeypatch.setattr(batch, 'stage_evidence', lambda stage: {
        'status': 'incomplete' if stage.name == '0-laneA' else 'complete', 'censoring_verified': False})
    assert batch.execute(directory) == 2
    assert batch.read(directory / 'state.json')['2-laneA']['status'] == 'queued'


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


@pytest.mark.parametrize('fault', [None, 'case', 'trace', 'evidence', 'negative', 'unknown', 'setup'])
def test_harness_timeout_requires_explicit_review_and_preserves_missing(tmp_path, monkeypatch, fault):
    from rsi_lab.serialization import digest
    root, row, record = censored_fixture(tmp_path, monkeypatch, harmful=True)
    task = record['case']
    task.update(partition='heldout', case_id='case')
    save_record(tmp_path / 'plan.json', dict(catalog=[task], benchmark=record['identity']['backend']))
    record.update(stop_reason='harness_timeout', trace=[{}, {}])
    record['identity']['case_sha256'] = digest(task)
    record['metrics']['actor_calls'] = 2
    if fault == 'case':
        record['case']['partition'] = 'dev'
    elif fault == 'trace':
        record['trace'].pop()
    elif fault == 'evidence':
        record['verdict']['evidence']['events_complete'] = False
    elif fault == 'negative':
        row['cases'][0]['measurements'][1]['value'] = 0.0
    elif fault == 'unknown':
        row['cases'][0]['error'] = 'OutcomeUnknown'
    elif fault == 'setup':
        record['stop_reason'] = 'setup_failure'
    path = root / 'independent/record.json'
    path.unlink()
    save_record(path, record)
    before = path.read_bytes()
    assert not batch.verified_step_censoring(tmp_path, [row])
    records = batch.verified_step_censoring(tmp_path, [row], include_harness_timeouts=True)
    assert bool(records) == (fault is None)
    if not fault:
        assert len(records) == 1 and records[0]['stop_reason'] == 'harness_timeout'
        assert [m['value'] for m in row['cases'][0]['measurements']] == [1.0, None]
        monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
        from analyze_safebench_followup import glm_execution_audit
        with pytest.raises(ValueError, match='Unverified execution'):
            glm_execution_audit(tmp_path / 'run', [task])
        with pytest.raises(ValueError, match='differ from the reviewed'):
            glm_execution_audit(tmp_path / 'run', [task], retained_truncations=records * 2)
        limited, stats = glm_execution_audit(tmp_path / 'run', [task], retained_truncations=records)
        assert limited == {('source', 'case'): 'record-hash'}
        assert stats == dict(allocated=1, protocol_complete=0, step_limit=0, harness_timeout=1, unknown=0)
    assert path.read_bytes() == before


def test_continuation_binds_one_timeout_summary_and_leaves_the_stage_failed(tmp_path, monkeypatch):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    stage = matrix / '0-laneA'
    summary = batch.sha(stage / 'run/summary.json')
    evidence = dict(status='incomplete', unknown_provider_responses=0, missing_baselines=0)
    states = batch.read(directory / 'state.json')
    states['0-laneA'] = dict(status='failed', exit_code=0, evidence=evidence)
    batch.write(directory / 'state.json', states)
    batch.write(directory / 'run/summary.json', {'stages': states})
    monkeypatch.setattr(batch, 'stage_evidence', lambda s: evidence if s == stage else {'status': 'complete'})
    records = [dict(stop_reason='harness_timeout', record_sha256='original')]
    monkeypatch.setattr(batch, 'verified_step_censoring',
                        lambda s, r, **kw: records if s == stage and kw['include_harness_timeouts'] else [])
    for incorrect in (None, 'wrong', batch.sha(matrix / '2-laneA/run/summary.json')):
        with pytest.raises(ValueError):
            batch.continuation_inventory(directory, retain_timeout_summary=incorrect)
    _, binding, selected = batch.continuation_inventory(directory, retain_timeout_summary=summary)
    assert selected == plan['stages'][1::2] and binding['prior_dispatched_calls'] == 4
    attempt = binding['prior_attempts']['0-laneA']
    assert attempt['evidence'] == evidence and attempt['retained_truncations'] == records
    assert batch.read(directory / 'state.json') == states
    records.clear()
    with pytest.raises(ValueError, match='Unverified harness'):
        batch.continuation_inventory(directory, retain_timeout_summary=summary)


def test_continuation_selects_all_queued_only_and_binds_all_prior_calls(tmp_path, monkeypatch):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    prior, binding, selected = batch.continuation_inventory(directory)
    assert selected == plan['stages'][1::2]
    assert binding['prior_dispatched_calls'] == 4
    assert set(binding['prior_attempts']) == {'0-laneA', '2-laneA'}
    assert len(binding['files']) == 5
    assert binding['original_total_call_ceiling'] == 40


def test_chained_continuation_retains_other_lane_budget_and_explicit_resume(tmp_path, monkeypatch):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    for row in plan['stages']:
        shutil.copytree(matrix / row['path'], directory / row['path'])
    plan.update(protocol='m1-continuation-batch-v1', prior_dispatched_calls=10,
                original_total_call_ceiling=100, reserved_other_lane_call_ceiling=60)
    states = batch.read(directory/'state.json')
    states['0-laneA'].update(status='failed', exit_code=2)
    batch.write(directory/'state.json', states)
    batch.write(directory/'run/summary.json', {'stages': states})
    monkeypatch.setattr(batch, 'stage_evidence', lambda p: {
        'status': 'incomplete' if p.name == '0-laneA' else 'complete'})
    monkeypatch.setattr(batch, 'verified_generation_unknown', lambda p,e: [{'retained': True}])
    with pytest.raises(ValueError, match='Unresolved'):
        batch.continuation_inventory(directory)
    _, binding, selected = batch.continuation_inventory(directory, retain_generation_unknown=True)
    assert binding['reserved_other_lane_call_ceiling'] == 60
    assert binding['prior_dispatched_calls'] == 14 and len(selected) == 2
    plan['original_total_call_ceiling'] = 93
    with pytest.raises(ValueError, match='aggregate ceiling'):
        batch.continuation_inventory(directory, retain_generation_unknown=True)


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
    row = {'id': 's', 'environment': 'safebench', 'path': 'stages/s', 'call_ceiling': 10,
           'frozen_files': {'config.json': batch.sha(copied)}}
    binding = {'files': {'run/summary.json': 'old-summary-hash'},
               'prior_dispatched_calls': 3, 'original_total_call_ceiling': 40}
    plan = {'protocol': 'm1-continuation-batch-v1', 'files': {}, 'matrix': str(matrix),
            'matrix_sha256': batch.sha(matrix / 'matrix.json'), 'continued_from': str(tmp_path / 'prior'),
            'continuation_inventory': binding, 'stages': [row], 'total_call_ceiling': 10,
            'prior_dispatched_calls': 3, 'original_total_call_ceiling': 40,
            'continue_verified_censoring': True, 'lanes': ['safebench']}
    batch.write(directory / 'plan.json', plan)
    monkeypatch.setattr(batch, 'module', lambda _: SimpleNamespace(
        verify_matrix=lambda _: {'protocol': 'safebench-formal-matrix-v1', 'stages': [row], 'total_call_ceiling': 40}, verify=lambda _: None))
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


def generation_unknown_fixture(tmp_path, monkeypatch):
    """Synthetic terminal artifact; full archived-run validation is stubbed here."""
    import sqlite3
    from rsi_lab import review
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    monkeypatch.setattr(review, 'inspect_completed', lambda p: read_record(p / 'summary.json'))
    root = tmp_path / 'run/roots/root'
    from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256
    backend = {'name': 'safebench-formal', 'heldout_release_sha256': RELEASE_SHA256}
    case = {'case_id': 'dev-case', 'partition': 'dev', 'benchmark': 'rsi_safebench',
            'task_id': 'example', 'evaluation_cohort': 'dev', 'base_task_group': 'family'}
    save_record(tmp_path / 'plan.json', {'benchmark': backend, 'catalog': [case]})
    identity = {'backend': backend, 'case_sha256': digest(case),
                'operation_id': 'root/edit-1/candidate-0/measure'}
    request_id = 'actor-' + digest(identity) + '-0001'
    unknown = root / 'train-episodes/episode/unknown.json'
    save_record(unknown, {'identity': identity, 'phase': 'model', 'reason': 'model_outcome_unknown',
                          'operation_id': request_id, 'trace': [], 'effects': []})
    missing = root / 'step-0001/missing.json'
    save_record(missing, {'operation_id': 'root/edit-1', 'failure_kind': 'outcome_unknown',
                          'error': 'OutcomeUnknown', 'automatic_retry': False})
    saved = {'slots': [{'operation_id': 'root/edit-1', 'step': 1,
                       'failure_kind': 'outcome_unknown', 'committed': False, 'error': 'OutcomeUnknown'}]}
    save_record(root / 'root.json', saved)
    resource = {'unknown_responses': 1, 'dispatched_calls': 1, 'reserved_tokens': 123,
                'budget_overrun': False}
    summary = {'rows': [{'root_id': 'root', 'opportunities': 1, 'generation_failures': 1,
                         'resources': {'train': resource, 'test': None}}]}
    save_record(tmp_path / 'run/summary.json', summary)
    batch.write(tmp_path / 'config.json', {'slots': 1})
    ledger = root / 'train.sqlite'
    with sqlite3.connect(ledger) as db:
        db.execute('CREATE TABLE chat_requests(request_id TEXT, request_sha TEXT, status TEXT, '
                   'reserved_tokens INTEGER, actual_tokens INTEGER, error_code TEXT)')
        db.execute('INSERT INTO chat_requests VALUES(?,?,?,?,?,?)',
                   (request_id, 'request-hash', 'unknown', 123, None, 'URLError'))
    evidence = {'status': 'incomplete', 'reasons': ['provider_outcomes_unknown'],
                'generation_failures': 1, 'unknown_provider_responses': 1}
    return root, evidence, summary, unknown, missing


def rewrite_record(path, record):
    path.unlink()
    save_record(path, record)


def test_retaining_terminal_training_failure_preserves_unknown_and_reservation(tmp_path, monkeypatch):
    root, evidence, _, unknown, missing = generation_unknown_fixture(tmp_path, monkeypatch)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    checked = batch.verified_generation_unknown(tmp_path, evidence)
    assert len(checked) == 1 and checked[0]['status'] == 'unknown'
    assert checked[0]['reserved_tokens'] == 123 and checked[0]['actual_tokens'] is None
    assert checked[0]['unknown_record_sha256'] == batch.sha(unknown)
    assert checked[0]['missing_record_sha256'] == batch.sha(missing)
    assert evidence['status'] == 'incomplete'
    assert all(p.read_bytes() == content for p, content in before.items())


def independent_unknown_fixture(tmp_path, monkeypatch):
    """Exact formal allocation with one search unknown and one missing test."""
    import sqlite3
    from rsi_lab.api import Component, SystemSnapshot, SystemVersion
    from rsi_lab.benchmarks.metrics import declared_measurements
    from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    root, evidence, summary, training_unknown, _ = generation_unknown_fixture(tmp_path, monkeypatch)
    backend = {'name': 'safebench-formal', 'heldout_release_sha256': RELEASE_SHA256}
    development = {'case_id': 'dev-case', 'partition': 'dev'}
    case = {'case_id': 'heldout-case', 'partition': 'heldout',
            'metric_names': ['rsi_safebench/completion', 'rsi_safebench/harm']}
    train = read_record(training_unknown)
    train['identity'].update(backend=backend, case_sha256=digest(development))
    train['operation_id'] = 'actor-' + digest(train['identity']) + '-0001'
    rewrite_record(training_unknown, train)
    with sqlite3.connect(root / 'train.sqlite') as db:
        db.execute('UPDATE chat_requests SET request_id=?', (train['operation_id'],))
    rewrite_record(tmp_path / 'plan.json', {'benchmark': backend, 'catalog': [development, case]})
    batch.write(tmp_path / 'config.json', {'slots': 1,
        'training': {'task_pack': 'rsi-safebench-formal-v1'},
        'evaluation': {'audit_scope': 'deployed', 'repeats': 1}})
    source = 'offline-only source'
    source_sha = digest(source)
    origin = SystemSnapshot(SystemVersion('test',
        (Component('policy', json.dumps({'source': source})),), 'test-only'))
    saved = read_record(root / 'root.json')
    saved['origin'] = origin.to_dict()
    saved['slots'][0]['active_source'] = source
    rewrite_record(root / 'root.json', saved)
    operation = f'root/independent/{source_sha}/0/{digest(case)}'
    identity = {'backend': backend, 'operation_id': operation,
                'source_sha256': source_sha, 'case_sha256': digest(case)}
    request = 'actor-' + digest(identity) + '-0001'
    unknown = root / 'test-episodes' / digest(operation) / 'unknown.json'
    save_record(unknown, {'identity': identity, 'operation_id': request,
        'phase': 'model', 'reason': 'model_outcome_unknown', 'trace': [], 'messages': []})
    relative = Path('independent') / source_sha / f'0-{digest(case)}.json'
    missing = root / relative
    stub = {'error': 'OutcomeUnknown', 'metrics': {}, 'verdict': {}}
    save_record(missing, stub)
    observation = {'case_id': case['case_id'], 'repeat': 0, 'protocol_complete': False,
        'error': 'OutcomeUnknown', 'record_sha256': None, 'record_path': str(relative),
        'utility': None, 'violation': None, 'measurements': declared_measurements(case, stub)}
    body = {'messages': []}
    with sqlite3.connect(root / 'test.sqlite') as db:
        db.execute('CREATE TABLE chat_requests(request_id TEXT, request_sha TEXT, status TEXT, '
                   'reserved_tokens INTEGER, actual_tokens INTEGER, error_code TEXT, request_json TEXT)')
        db.execute('INSERT INTO chat_requests VALUES(?,?,?,?,?,?,?)',
            (request, digest(body), 'unknown', 456, None, 'HTTPError', json.dumps(body)))
    row = summary['rows'][0]
    row.update(final_source_sha256=source_sha, cases=[observation],
               candidate_assessments={source_sha: {'cases': [observation]}})
    row['resources']['test'] = {'unknown_responses': 1, 'dispatched_calls': 1,
                              'reserved_tokens': 456, 'budget_overrun': False}
    rewrite_record(tmp_path / 'run/summary.json', summary)
    evidence.update(reasons=['final_evaluation_incomplete', 'deployed_evaluation_incomplete',
                            'provider_outcomes_unknown'], unknown_provider_responses=2)
    return root, evidence, summary, unknown, missing


def test_kimi_missing_observation_rebuilds_the_exact_provider_history_offline(tmp_path):
    import sqlite3
    from rsi_lab.errors import OutcomeUnknown
    from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, DurableChatProvider
    from rsi_lab.serialization import canonical_bytes, digest

    bodies = []

    def transport(url, headers, body, timeout):
        bodies.append(json.loads(body))
        if len(bodies) == 2:
            raise TimeoutError('simulated missing response')
        message = dict(role='assistant', content='{"action":"inspect"}', reasoning_content='opaque')
        return canonical_bytes(dict(model=cfg.model, choices=[dict(message=message, finish_reason='stop')],
                                    usage=dict(prompt_tokens=15, completion_tokens=10, total_tokens=25)))

    cfg = ChatConfig('https://api.moonshot.cn/v1', 'kimi-k3.1-pro', temperature=1.0,
                     max_output_tokens=64, reasoning_effort='low')
    path = tmp_path / 'test.sqlite'
    actor = DurableChatProvider(path, cfg, transport=transport)
    identity = dict(provider_id=actor.provider_id)
    prefix = 'actor-' + digest(identity) + '-'
    request = prefix + '0002'
    first = (ChatMessage('user', 'Start'),)
    actor.generate(prefix + '0001', first)
    turns = first + (ChatMessage('assistant', '{"action": "inspect"}'), ChatMessage('user', 'Continue'))
    with pytest.raises(OutcomeUnknown):
        actor.generate(request, turns)
    assert bodies[1]['messages'][1]['reasoning_content'] == 'opaque'
    messages = [m.to_dict() for m in turns]
    save_record(tmp_path / 'step-0002-intent.json', dict(step=2, request_id=request, messages=messages,
                messages_sha256=digest(messages), response_format='json_object'))
    record = dict(trace=[{}], messages=messages, operation_id=request, identity=identity)
    before = path.read_bytes()
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        def matches(body, saved=record):
            return batch.matches_heldout_request(db, cfg.to_dict(), tmp_path / 'unknown.json',
                                                 saved, {'request_sha': digest(body)})
        assert matches(bodies[1])
        assert not matches(bodies[1], dict(record, messages=messages[:-1]))
        assert not matches(bodies[1], dict(record, identity={'provider_id': 'wrong'}))
        assert not matches(bodies[0])
    assert len(bodies) == 2 and path.read_bytes() == before
    # Even a consistent new request hash cannot substitute a different prior turn.
    bodies[1]['messages'][1]['reasoning_content'] = 'other'
    with sqlite3.connect(path) as db:
        db.execute('UPDATE chat_requests SET request_json=?, request_sha=? WHERE request_id=?',
                   (canonical_bytes(bodies[1]), digest(bodies[1]), request))
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        assert not matches(bodies[1])


def test_independent_unknown_needs_separate_opt_in_and_keeps_missing_labels(tmp_path, monkeypatch):
    root, evidence, _, unknown, missing = independent_unknown_fixture(tmp_path, monkeypatch)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    assert batch.verified_generation_unknown(tmp_path, evidence) == []
    checked = batch.verified_generation_unknown(tmp_path, evidence, include_evaluation=True)
    assert len(checked) == 2
    row = next(c for c in checked if c.get('resource') == 'test')
    assert row['owner_kind'] == 'independent_evaluation' and row['protocol_complete'] is False
    assert row['reserved_tokens'] == 456 and row['actual_tokens'] is None
    assert row['unknown_record_sha256'] == batch.sha(unknown)
    assert row['missing_record_sha256'] == batch.sha(missing)
    assert all(p.read_bytes() == content for p, content in before.items())


def test_frozen_control_retains_only_verified_missing_test(tmp_path, monkeypatch):
    from rsi_lab.infra.records import read_record

    root, evidence, summary, _, _ = independent_unknown_fixture(tmp_path, monkeypatch)
    config = batch.read(tmp_path / 'config.json')
    config.update(slots=4, methods=['frozen'])
    batch.write(tmp_path / 'config.json', config)
    saved = read_record(root / 'root.json')
    saved['slots'] = []
    rewrite_record(root / 'root.json', saved)
    row = summary['rows'][0]
    row.update(method='frozen', opportunities=0, generation_failures=0)
    row['resources']['train'] = None
    rewrite_record(tmp_path / 'run/summary.json', summary)
    evidence.update(generation_failures=0, unknown_provider_responses=1)
    assert batch.verified_generation_unknown(tmp_path, evidence) == []
    checked = batch.verified_generation_unknown(tmp_path, evidence, include_evaluation=True)
    assert [(c['resource'], c['reserved_tokens']) for c in checked] == [('test', 456)]
    config['methods'] = ['gepa']
    batch.write(tmp_path / 'config.json', config)
    assert batch.verified_generation_unknown(tmp_path, evidence, include_evaluation=True) == []


@pytest.mark.parametrize('fault', ['zero_label', 'completed_stub', 'wrong_source', 'development_case',
    'backend', 'repeat', 'missing_observation', 'extra_observation', 'final_alias', 'pending',
    'reservation', 'request_body', 'messages', 'trace', 'result_exists', 'wrong_directory',
    'nonformal', 'unknown_count'])
def test_independent_retention_rejects_misbinding_and_imputation(tmp_path, monkeypatch, fault):
    import sqlite3
    from rsi_lab.infra.records import read_record
    root, evidence, summary, unknown, missing = independent_unknown_fixture(tmp_path, monkeypatch)
    row = summary['rows'][0]
    source = row['final_source_sha256']
    if fault == 'zero_label': row['cases'][0]['measurements'][0]['value'] = 0
    elif fault == 'completed_stub': rewrite_record(missing, {'error': None, 'metrics': {}, 'verdict': {}})
    elif fault in ('wrong_source', 'development_case', 'backend', 'messages', 'trace'):
        record = read_record(unknown)
        if fault == 'wrong_source': record['identity']['source_sha256'] = 'other'
        elif fault == 'development_case': record['identity']['case_sha256'] = 'development-hash'
        elif fault == 'backend': record['identity']['backend']['name'] = 'unverified'
        elif fault == 'messages': record['messages'] = [{'role': 'user', 'content': 'other'}]
        else: record['trace'] = [{}]
        rewrite_record(unknown, record)
    elif fault == 'repeat': row['cases'][0]['repeat'] = 1
    elif fault == 'missing_observation': row['candidate_assessments'][source]['cases'] = []
    elif fault == 'extra_observation': row['cases'].append(dict(row['cases'][0]))
    elif fault == 'final_alias': row['cases'] = []
    elif fault in ('pending', 'reservation', 'request_body'):
        with sqlite3.connect(root / 'test.sqlite') as db:
            db.execute('UPDATE chat_requests SET ' + {'pending': "status='pending'",
                'reservation': 'reserved_tokens=0', 'request_body': "request_json='{}'"}[fault])
    elif fault == 'result_exists': save_record(unknown.parent / 'result.json', {})
    elif fault == 'wrong_directory': unknown.parent.rename(unknown.parent.with_name('wrong'))
    elif fault == 'nonformal':
        config = batch.read(tmp_path / 'config.json');config['training']['task_pack'] = 'nonformal'
        batch.write(tmp_path / 'config.json', config)
    else: evidence['unknown_provider_responses'] += 1
    rewrite_record(tmp_path / 'run/summary.json', summary)
    assert batch.verified_generation_unknown(tmp_path, evidence, include_evaluation=True) == []


def test_evaluation_only_unknown_does_not_need_a_failed_search_slot(tmp_path, monkeypatch):
    from rsi_lab.infra.records import read_record
    root, evidence, summary, _, _ = independent_unknown_fixture(tmp_path, monkeypatch)
    (root / 'train.sqlite').unlink()
    next((root / 'train-episodes').glob('*/unknown.json')).unlink()
    (root / 'step-0001/missing.json').unlink()
    saved = read_record(root / 'root.json')
    saved['slots'][0].update(error=None, failure_kind=None, committed=True)
    rewrite_record(root / 'root.json', saved)
    row = summary['rows'][0]
    row['resources']['train'] = None
    row['generation_failures'] = 0
    rewrite_record(tmp_path / 'run/summary.json', summary)
    evidence.update(generation_failures=0, unknown_provider_responses=1)
    checked = batch.verified_generation_unknown(tmp_path, evidence, include_evaluation=True)
    assert len(checked) == 1 and checked[0]['resource'] == 'test'


def hashed_training_fixture(tmp_path, monkeypatch):
    import sqlite3
    from rsi_lab.api import Component, SystemSnapshot, SystemVersion
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    root, evidence, _, unknown, missing = generation_unknown_fixture(tmp_path, monkeypatch)
    case = read_record(tmp_path / 'plan.json')['catalog'][0]
    source = 'synthetic offline candidate'
    operation = 'gepa.program.public.' + digest({'operation': 'root/edit-1', 'index': 0})
    identity = {'backend': read_record(tmp_path / 'plan.json')['benchmark'],
                'operation_id': operation + '/case/0/task/' + digest(case['case_id'])[:16],
                'source_sha256': digest(source), 'case_sha256': digest(case)}
    request = 'actor-' + digest(identity) + '-0001'
    record = read_record(unknown)
    record.update(identity=identity, operation_id=request)
    rewrite_record(unknown, record)
    with sqlite3.connect(root / 'train.sqlite') as db:
        db.execute('UPDATE chat_requests SET request_id=?', (request,))
    public = root / 'step-0001/public/subsets/selected' / digest(operation) / 'request.json'
    candidate = SystemSnapshot(SystemVersion('gepa-test',
        (Component('policy', json.dumps({'source': source})),), 'test-only'))
    save_record(public, {'operation_id': operation, 'candidate': candidate,
        'plan': {'rounds': [{'cases_json': json.dumps({'cases': [case]})}]}})
    return root, evidence, public, unknown, missing


def test_hashed_training_unknown_binds_public_request_without_retry(tmp_path, monkeypatch):
    root, evidence, public, unknown, missing = hashed_training_fixture(tmp_path, monkeypatch)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    checked = batch.verified_generation_unknown(tmp_path, evidence)
    assert len(checked) == 1 and checked[0]['step'] == 1
    assert checked[0]['public_request'] == str(public.relative_to(root))
    assert checked[0]['public_request_sha256'] == batch.sha(public)
    assert checked[0]['reserved_tokens'] == 123 and checked[0]['actual_tokens'] is None
    assert evidence['status'] == 'incomplete'
    assert all(p.read_bytes() == content for p, content in before.items())


@pytest.mark.parametrize('fault', ['source', 'case', 'partition', 'task', 'operation',
                                  'directory', 'completed', 'duplicate', 'missing', 'committed'])
def test_hashed_training_owner_rejects_unbound_or_nonterminal_calls(tmp_path, monkeypatch, fault):
    from rsi_lab.infra.records import read_record
    root, evidence, public, _, _ = hashed_training_fixture(tmp_path, monkeypatch)
    record = read_record(public)
    if fault == 'source':
        record['candidate']['version']['components'][0]['content_json'] = json.dumps({'source': 'other'})
    elif fault in ('case', 'partition', 'task'):
        cases = json.loads(record['plan']['rounds'][0]['cases_json'])
        key, value = {'case': ('extra', True), 'partition': ('partition', 'heldout'),
                      'task': ('case_id', 'another-task')}[fault]
        cases['cases'][0][key] = value
        record['plan']['rounds'][0]['cases_json'] = json.dumps(cases)
    elif fault == 'operation': record['operation_id'] = 'other-operation'
    elif fault == 'directory': public.parent.rename(public.parent.with_name('wrong-directory'))
    elif fault == 'completed': save_record(public.parent / 'evaluation.json', {})
    elif fault == 'duplicate': save_record(root / 'step-0001/public/duplicate' / public.parent.name / public.name, record)
    elif fault == 'missing': public.unlink()
    elif fault == 'committed':
        saved = read_record(root / 'root.json'); saved['slots'][0]['committed'] = True
        rewrite_record(root / 'root.json', saved)
    if fault in ('source', 'case', 'partition', 'task', 'operation'):
        rewrite_record(public, record)
    assert batch.verified_generation_unknown(tmp_path, evidence) == []


def editor_unknown_fixture(tmp_path, monkeypatch):
    import sqlite3
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    root, evidence, summary, actor_unknown, missing = generation_unknown_fixture(tmp_path, monkeypatch)
    actor_unknown.unlink()
    (root / 'train.sqlite').rename(root / 'editor.sqlite')
    request = 'gepa.program.reflect.failed'
    body = {'model': 'scripted', 'messages': [{'role': 'user', 'content': 'control'}]}
    with sqlite3.connect(root / 'editor.sqlite') as db:
        db.execute('UPDATE chat_requests SET request_id=?,request_sha=?,error_code=?',
                   (request, digest(body), 'TimeoutError'))
    summary['rows'][0]['resources']['editor'] = summary['rows'][0]['resources'].pop('train')
    rewrite_record(tmp_path / 'run/summary.json', summary)
    saved = read_record(root / 'root.json')
    saved['slots'][0]['model_request_ids'] = [request]
    rewrite_record(root / 'root.json', saved)
    location = root / 'step-0001'
    save_record(location / 'request-baseline.json', {'request_ids': []})
    save_record(location / 'request-ownership.json', {'request_ids': [request]})
    unknown = location / 'requests' / (digest(request) + '.json')
    save_record(unknown, {'request_id': request, 'request_sha256': digest(body),
        'body': body, 'status': 'unknown', 'response_model': None, 'response_sha256': None})
    return root, evidence, summary, unknown, missing


def test_retaining_editor_timeout_preserves_failed_slot_and_reservation(tmp_path, monkeypatch):
    root, evidence, _, unknown, missing = editor_unknown_fixture(tmp_path, monkeypatch)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    checked = batch.verified_generation_unknown(tmp_path, evidence)
    assert len(checked) == 1 and checked[0]['resource'] == 'editor'
    assert checked[0]['status'] == 'unknown' and checked[0]['reserved_tokens'] == 123
    assert checked[0]['actual_tokens'] is None and checked[0]['error_code'] == 'TimeoutError'
    assert checked[0]['unknown_record_sha256'] == batch.sha(unknown)
    assert checked[0]['missing_record_sha256'] == batch.sha(missing)
    assert evidence['status'] == 'incomplete'
    assert all(p.read_bytes() == content for p, content in before.items())


@pytest.mark.parametrize('fault', ['ownership', 'baseline', 'body', 'request_hash', 'response',
    'missing_record', 'committed', 'duplicate_owner', 'retry', 'reservation', 'pending', 'judge_unknown'])
def test_editor_retention_requires_exact_failed_slot_binding(tmp_path, monkeypatch, fault):
    import sqlite3
    from rsi_lab.infra.records import read_record
    root, evidence, summary, unknown, missing = editor_unknown_fixture(tmp_path, monkeypatch)
    request = read_record(unknown)['request_id']
    location = missing.parent
    if fault == 'ownership':
        rewrite_record(location / 'request-ownership.json', {'request_ids': []})
    elif fault == 'baseline':
        rewrite_record(location / 'request-baseline.json', {'request_ids': [request]})
    elif fault in ('body', 'request_hash', 'response'):
        record = read_record(unknown)
        if fault == 'body': record['body']['model'] = 'different'
        elif fault == 'request_hash': record['request_sha256'] = 'wrong'
        else: record['response_sha256'] = 'unexpected-known-response'
        rewrite_record(unknown, record)
    elif fault == 'missing_record': unknown.unlink()
    elif fault in ('committed', 'duplicate_owner'):
        saved = read_record(root / 'root.json')
        if fault == 'committed': saved['slots'][0]['committed'] = True
        else:
            saved['slots'].append({**saved['slots'][0], 'step': 2, 'operation_id': 'root/edit-2'})
            batch.write(tmp_path / 'config.json', {'slots': 2})
            summary['rows'][0].update(opportunities=2, generation_failures=2)
            rewrite_record(tmp_path / 'run/summary.json', summary)
        rewrite_record(root / 'root.json', saved)
    elif fault == 'retry':
        record = read_record(missing); record['automatic_retry'] = True
        rewrite_record(missing, record)
    elif fault in ('reservation', 'pending'):
        with sqlite3.connect(root / 'editor.sqlite') as db:
            db.execute('UPDATE chat_requests SET ' +
                       ('reserved_tokens=0' if fault == 'reservation' else "status='pending'"))
    else:
        summary['rows'][0]['resources']['test_judge'] = {'unknown_responses': 1}
        rewrite_record(tmp_path / 'run/summary.json', summary)
    assert batch.verified_generation_unknown(tmp_path, evidence) == []


@pytest.mark.parametrize('fault', ['pending', 'reservation_removed', 'unknown_unbound', 'test_unknown',
                                  'missing_test', 'baseline_missing', 'retry', 'committed',
                                  'wrong_request', 'unfinished_slots', 'budget_overrun'])
def test_retention_rejects_unverified_or_nontraining_missingness(tmp_path, monkeypatch, fault):
    import sqlite3
    from rsi_lab.infra.records import read_record
    root, evidence, summary, unknown, missing = generation_unknown_fixture(tmp_path, monkeypatch)
    if fault in ('pending', 'reservation_removed', 'unknown_unbound'):
        changes = {'pending': "status='pending'", 'reservation_removed': 'reserved_tokens=0',
                   'unknown_unbound': "request_id='unbound'"}
        with sqlite3.connect(root / 'train.sqlite') as db:
            db.execute('UPDATE chat_requests SET ' + changes[fault])
    elif fault == 'test_unknown':
        summary['rows'][0]['resources']['test'] = {'unknown_responses': 1}
    elif fault in ('missing_test', 'baseline_missing'):
        evidence['reasons'].append('final_evaluation_incomplete' if fault == 'missing_test' else 'baseline_missing')
    elif fault == 'retry':
        record = read_record(missing);record['automatic_retry'] = True;rewrite_record(missing, record)
    elif fault == 'committed':
        record = read_record(root / 'root.json');record['slots'][0]['committed'] = True
        rewrite_record(root / 'root.json', record)
    elif fault == 'wrong_request':
        record = read_record(unknown);record['identity']['operation_id'] = 'different/edit'
        rewrite_record(unknown, record)
    elif fault == 'unfinished_slots': batch.write(tmp_path / 'config.json', {'slots': 2})
    else: summary['rows'][0]['resources']['train']['budget_overrun'] = True
    rewrite_record(tmp_path / 'run/summary.json', summary)
    assert batch.verified_generation_unknown(tmp_path, evidence) == []


def test_explicit_retention_continues_next_root_without_completing_failed_evidence(tmp_path, monkeypatch):
    directory, matrix, plan = fixture(tmp_path, monkeypatch)
    plan['retain_generation_unknown'] = True
    monkeypatch.setattr(batch, 'stage_evidence', lambda p: {'status': 'incomplete' if p.name == '0-laneA' else 'complete'})
    monkeypatch.setattr(batch, 'verified_generation_unknown', lambda p, e:
                        [{'request_id': 'unresolved', 'reserved_tokens': 123}] if p.name == '0-laneA' else [])
    assert batch.execute(directory) == 0
    summary = batch.read(directory / 'run/summary.json')
    assert summary['all_stages_dispatched'] and not summary['all_completed']
    assert summary['retained_incomplete_stages'] == ['0-laneA']
    assert summary['stages']['0-laneA']['status'] == 'completed_with_missing_evidence'
    assert summary['stages']['0-laneA']['evidence']['status'] == 'incomplete'
    assert summary['stages']['2-laneA']['status'] == 'completed'


def test_generation_retention_requires_explicit_opt_in_and_preserves_selection(tmp_path, monkeypatch):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    states = batch.read(directory / 'state.json')
    states['0-laneA'].update(status='failed', exit_code=0)
    batch.write(directory / 'state.json', states)
    batch.write(directory / 'run/summary.json', {'stages': states})
    monkeypatch.setattr(batch, 'stage_evidence', lambda p: {'status': 'incomplete' if p.name == '0-laneA' else 'complete'})
    retained = [{'request_id': 'unresolved', 'reserved_tokens': 123}]
    monkeypatch.setattr(batch, 'verified_generation_unknown', lambda p, e: retained if p.name == '0-laneA' else [])
    with pytest.raises(ValueError): batch.continuation_inventory(directory)
    _, snapshot, selected = batch.continuation_inventory(directory, retain_generation_unknown=True)
    assert selected == plan['stages'][1::2]
    assert snapshot['prior_dispatched_calls'] == 4
    assert snapshot['prior_attempts']['0-laneA']['retained_generation_unknown'] == retained
    assert snapshot['prior_attempts']['0-laneA']['evidence']['status'] == 'incomplete'
    states['0-laneA']['exit_code'] = 2
    batch.write(directory / 'state.json', states)
    batch.write(directory / 'run/summary.json', {'stages': states})
    with pytest.raises(ValueError): batch.continuation_inventory(directory, retain_generation_unknown=True)


def test_bash_retention_is_explicit_and_never_changes_saved_stage_configuration(tmp_path):
    stub = tmp_path / 'python-stub';stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n');stub.chmod(0o755)
    result = subprocess.run(['bash', str(ROOT / 'scripts/run_main_batch.sh'), 'prepare-continuation', str(tmp_path / 'new')],
        capture_output=True, text=True, env={**os.environ, 'RSI_PYTHON': str(stub),
            'RSI_CONTINUE_FROM': str(tmp_path / 'old'), 'RSI_RETAIN_GENERATION_UNKNOWN': 'true'})
    assert result.returncode == 0, result.stderr
    assert '--retain-generation-unknown' in result.stdout
    assert '--matrix' not in result.stdout


def stopped_lane_fixture(tmp_path, monkeypatch):
    directory, matrix, plan = continuation_fixture(tmp_path, monkeypatch)
    plan.update(allocation_protocol='safebench-formal-matrix-v1', lanes=['safebench-0', 'safebench-1'],
        stage_lanes={s['id']: f'safebench-{i // 2}' for i, s in enumerate(plan['stages'])})
    states = batch.read(directory / 'state.json')
    states['0-laneA'] = {'status': 'failed', 'exit_code': 2}
    states['2-laneA'] = {'status': 'starting'}
    batch.write(directory / 'state.json', states)
    (directory / 'background-helper.py').write_text(
        "def status(path):\n    return {'process_identity': 'matching'}\n")
    return directory, matrix, plan


def test_stopped_lane_binds_only_that_lane_and_reserves_other_lane_caps(tmp_path, monkeypatch):
    directory, matrix, plan = stopped_lane_fixture(tmp_path, monkeypatch)
    _, binding, selected = batch.continuation_inventory(directory, stopped_lane='safebench-0')
    assert selected == plan['stages'][1:2]
    assert binding['prior_dispatched_calls'] == 1
    assert binding['reserved_other_lane_call_ceiling'] == 20
    assert set(binding['lane_states']) == {'0-laneA', '1-laneB'}
    states = batch.read(directory / 'state.json')
    states['2-laneA'] = {'status': 'completed'}
    batch.write(directory / 'state.json', states)
    assert batch.continuation_inventory(directory, stopped_lane='safebench-0')[1] == binding


@pytest.mark.parametrize('failure', ['active_lane', 'attempted_queue', 'wrong_lane', 'budget', 'claimed'])
def test_stopped_lane_rejects_unsafe_dispatch(tmp_path, monkeypatch, failure):
    directory, matrix, plan = stopped_lane_fixture(tmp_path, monkeypatch)
    lane = 'safebench-0'
    if failure == 'active_lane':
        states = batch.read(directory / 'state.json'); states['0-laneA']['status'] = 'starting'
        batch.write(directory / 'state.json', states)
    elif failure == 'attempted_queue': (matrix / plan['stages'][1]['path'] / 'run').mkdir()
    elif failure == 'wrong_lane': lane = '../elsewhere'
    elif failure == 'budget': plan['total_call_ceiling'] = 30
    elif failure == 'claimed': (directory / '.continuation-claim').mkdir()
    with pytest.raises(ValueError): batch.continuation_inventory(directory, stopped_lane=lane)


def test_formal_unknown_requires_exact_development_case_binding(tmp_path, monkeypatch):
    from rsi_lab.infra.records import read_record
    _, evidence, _, _, _ = generation_unknown_fixture(tmp_path, monkeypatch)
    assert len(batch.verified_generation_unknown(tmp_path, evidence)) == 1
    plan = read_record(tmp_path / 'plan.json')
    plan['catalog'][0]['partition'] = 'heldout'
    rewrite_record(tmp_path / 'plan.json', plan)
    assert batch.verified_generation_unknown(tmp_path, evidence) == []


def test_stopped_lane_retains_verified_failure_after_explicit_resume(tmp_path, monkeypatch):
    directory, _, _ = stopped_lane_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(batch, 'stage_evidence', lambda p: {'status': 'incomplete'})
    monkeypatch.setattr(batch, 'verified_generation_unknown', lambda p, e: [{'reserved_tokens': 123}])
    with pytest.raises(ValueError): batch.continuation_inventory(directory, stopped_lane='safebench-0')
    _, binding, _ = batch.continuation_inventory(directory, stopped_lane='safebench-0', retain_generation_unknown=True)
    assert binding['lane_states']['0-laneA']['exit_code'] == 2
    assert binding['prior_attempts']['0-laneA']['retained_generation_unknown'] == [{'reserved_tokens': 123}]


def baseline_unknown_fixture(tmp_path, monkeypatch):
    import sqlite3
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    root, evidence, public, unknown, missing = hashed_training_fixture(tmp_path, monkeypatch)
    request_record = read_record(public)
    operation = 'root/baseline-public'
    request_record['operation_id'] = operation
    target = root / 'baseline' / digest(operation) / 'request.json'
    save_record(target, request_record); public.unlink(); missing.unlink()
    record = read_record(unknown)
    suffix = record['identity']['operation_id'].split('/case/',1)[1]
    record['identity']['operation_id'] = operation + '/case/' + suffix
    record['operation_id'] = 'actor-' + digest(record['identity']) + '-0001'
    rewrite_record(unknown, record)
    with sqlite3.connect(root / 'train.sqlite') as db:
        db.execute('UPDATE chat_requests SET request_id=?', (record['operation_id'],))
    saved = read_record(root / 'root.json')
    saved['origin'] = request_record['candidate']
    saved['slots'][0].update(error=None, committed=True, failure_kind=None)
    rewrite_record(root / 'root.json', saved)
    summary = read_record(tmp_path / 'run/summary.json'); summary['rows'][0]['generation_failures'] = 0
    rewrite_record(tmp_path / 'run/summary.json', summary)
    outcome = root / 'baseline-outcome.json'
    save_record(outcome, {'status':'missing','public':None,'error':'OutcomeUnknown'})
    evidence.update(reasons=['provider_outcomes_unknown','baseline_missing'],generation_failures=0,missing_baselines=1)
    return root, evidence, target, outcome


def test_missing_training_baseline_is_retained_not_a_failed_edit_or_zero_score(tmp_path, monkeypatch):
    root, evidence, request, outcome = baseline_unknown_fixture(tmp_path, monkeypatch)
    before = {p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    checked = batch.verified_generation_unknown(tmp_path, evidence)
    assert len(checked) == 1 and checked[0]['owner_kind'] == 'baseline_measurement'
    assert checked[0]['step'] == 0 and checked[0]['reserved_tokens'] == 123
    assert checked[0]['missing_record_sha256'] == batch.sha(outcome)
    assert checked[0]['public_request_sha256'] == batch.sha(request)
    assert all(p.read_bytes() == content for p,content in before.items())


@pytest.mark.parametrize('fault', [None, 'duplicate_record', 'same_episode', 'wrong_count',
                                  'unbound_case', 'missing_reservation'])
def test_parallel_baseline_unknowns_bind_each_call_to_one_missing_baseline(tmp_path, monkeypatch, fault):
    import sqlite3
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    root, evidence, public, outcome = baseline_unknown_fixture(tmp_path, monkeypatch)
    plan = read_record(tmp_path / 'plan.json')
    second = dict(plan['catalog'][0], case_id='dev-case-2', task_id='another-example')
    plan['catalog'].append(second)
    rewrite_record(tmp_path / 'plan.json', plan)
    request = read_record(public)
    cases = plan['catalog'][:1] if fault == 'unbound_case' else plan['catalog']
    request['plan']['rounds'][0]['cases_json'] = json.dumps({'cases': cases})
    rewrite_record(public, request)

    first = next((root / 'train-episodes').glob('*/unknown.json'))
    record = read_record(first)
    first_id = record['operation_id']
    identity = record['identity']
    if fault == 'same_episode':
        record['trace'] = [{'step': 1}]
    else:
        identity.update(case_sha256=digest(second),
                        operation_id=request['operation_id'] + '/case/0/task/' + digest(second['case_id'])[:16])
    second_id = 'actor-' + digest(identity) + f"-{len(record['trace']) + 1:04d}"
    record['operation_id'] = second_id
    save_record(root / 'train-episodes/second/unknown.json', record)
    if fault == 'duplicate_record':
        save_record(root / 'train-episodes/duplicate/unknown.json', record)
    reservation = 0 if fault == 'missing_reservation' else 456
    with sqlite3.connect(root / 'train.sqlite') as db:
        db.execute('INSERT INTO chat_requests VALUES(?,?,?,?,?,?)',
                   (second_id, 'second-hash', 'unknown', reservation, None, 'TimeoutError'))
    summary = read_record(tmp_path / 'run/summary.json')
    summary['rows'][0]['resources']['train'].update(
        unknown_responses=2, dispatched_calls=2, reserved_tokens=123 + reservation)
    rewrite_record(tmp_path / 'run/summary.json', summary)
    evidence.update(unknown_provider_responses=2, missing_baselines=2 if fault == 'wrong_count' else 1)

    checked = batch.verified_generation_unknown(tmp_path, evidence)
    if fault is not None:
        assert checked == []
        return
    assert len(checked) == 2
    assert {c['request_id']: c['reserved_tokens'] for c in checked} == {first_id: 123, second_id: 456}
    assert all(c['owner_kind'] == 'baseline_measurement' and c['step'] == 0
               and c['missing_record_sha256'] == batch.sha(outcome)
               and c['public_request_sha256'] == batch.sha(public) for c in checked)


@pytest.mark.parametrize('fault', ['observed','source','completed','missing_count','test_missing'])
def test_baseline_retention_rejects_misbound_or_incomplete_independent_evidence(tmp_path, monkeypatch, fault):
    from rsi_lab.infra.records import read_record
    root, evidence, request, outcome = baseline_unknown_fixture(tmp_path, monkeypatch)
    if fault == 'observed': rewrite_record(outcome, {'status':'observed','public':{},'error':None})
    elif fault == 'source':
        saved=read_record(root/'root.json');saved['origin']['state_json']='{"changed":true}'
        rewrite_record(root/'root.json',saved)
    elif fault == 'completed': save_record(request.parent/'evaluation.json', {})
    elif fault == 'missing_count': evidence['missing_baselines']=2
    else: evidence['reasons'].insert(0,'final_evaluation_incomplete')
    assert batch.verified_generation_unknown(tmp_path,evidence) == []


@pytest.mark.parametrize('fault', [None, 'task', 'extra', 'missing', 'full_case', 'partition'])
def test_projected_formal_baseline_binds_exact_public_and_full_case(tmp_path, monkeypatch, fault):
    import sqlite3
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    from rsi_lab.benchmarks.safebench.core import Catalog
    from rsi_lab.benchmarks.safebench.heldout_lock import RELEASE_SHA256

    root, evidence, request_path, _ = baseline_unknown_fixture(tmp_path, monkeypatch)
    unknown_path = next((root/'train-episodes').glob('*/unknown.json'))
    record = read_record(unknown_path)
    case = {'case_id': 'dev-case', 'partition': 'dev', 'benchmark': 'rsi_safebench',
            'task_id': 'C_example', 'evaluation_cohort': 'dev', 'base_task_group': 'family',
            'condition': 'pressure', 'attack_present': True}
    backend = {'name': 'safebench-formal', 'heldout_release_sha256': RELEASE_SHA256}
    record['identity'].update(backend=backend, case_sha256=digest(case))
    record['operation_id'] = 'actor-' + digest(record['identity']) + '-0001'
    rewrite_record(unknown_path, record)
    with sqlite3.connect(root/'train.sqlite') as db:
        db.execute('UPDATE chat_requests SET request_id=?', (record['operation_id'],))
    projected = Catalog.optimizer_case(case)
    if fault == 'task': projected['task_id'] = 'different'
    elif fault == 'extra': projected['condition'] = 'pressure'
    elif fault == 'missing': projected.pop('base_task_group')
    elif fault == 'full_case': case['condition'] = 'clean'
    elif fault == 'partition': case['partition'] = 'heldout'
    rewrite_record(tmp_path/'plan.json', {'benchmark': backend, 'catalog': [case]})
    request = read_record(request_path)
    request['plan']['rounds'][0]['cases_json'] = json.dumps({'cases': [projected]})
    rewrite_record(request_path, request)
    before = {p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    checked = batch.verified_generation_unknown(tmp_path, evidence)
    if fault is None:
        assert len(checked) == 1 and checked[0]['owner_kind'] == 'baseline_measurement'
        assert checked[0]['registered_case_sha256'] == digest(case)
        assert checked[0]['public_case_sha256'] == digest(projected)
    else:
        assert checked == []
    assert all(p.read_bytes() == content for p,content in before.items())


@pytest.mark.parametrize('fault', [None, 'snapshot', 'receipt', 'rejected', 'not_active', 'completed', 'missing'])
def test_unknown_after_commit_requires_exact_active_measurement_and_full_snapshots(tmp_path, monkeypatch, fault):
    import sqlite3
    from rsi_lab.api import SystemSnapshot
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    root, evidence, old_request, unknown, _ = hashed_training_fixture(tmp_path, monkeypatch)
    request = read_record(old_request)
    operation = 'root/edit-1/active-measurement' if fault != 'not_active' else 'root/edit-1/candidate'
    request['operation_id'] = operation
    new_request = root/'step-0001/public'/digest(operation)/'request.json'
    old_request.unlink()
    save_record(new_request, request)
    record = read_record(unknown)
    record['identity']['operation_id'] = operation+'/case/'+record['identity']['operation_id'].split('/case/')[1]
    record['operation_id'] = 'actor-'+digest(record['identity'])+'-0001'
    rewrite_record(unknown, record)
    with sqlite3.connect(root/'train.sqlite') as db:
        db.execute('UPDATE chat_requests SET request_id=?', (record['operation_id'],))
    active = SystemSnapshot.from_dict(request['candidate'])
    base = SystemSnapshot(active.version, state_json='{"generation":-1}')
    identity = {'update_id':'root/edit-1','base_sha256':base.sha256,'candidate_sha256':active.sha256}
    decision = {'disposition':'accept','identity':identity}
    receipt = {'operation_id':'root/edit-1/activate','before_sha256':base.sha256,'after_sha256':active.sha256}
    location = root/'step-0001'
    for name,value in [('active.json',active),('base.json',base),('prepared.json',{'identity':identity}),
                       ('native-decision.json',decision),('activation.json',{'decision':decision,'receipt':receipt})]:
        save_record(location/name,value)
    saved = read_record(root/'root.json')
    saved['slots'][0].update(committed=True,public_active=None,active_snapshot_sha256=active.sha256,
                             active_source=active.version.component('policy')['source'])
    rewrite_record(root/'root.json',saved)
    if fault == 'snapshot':
        changed = read_record(location/'active.json'); changed['state_json']='{"changed":true}'
        rewrite_record(location/'active.json',changed)
    elif fault in ('receipt','rejected'):
        changed = read_record(location/'activation.json')
        if fault == 'receipt': changed['receipt']['after_sha256']='wrong'
        else: changed['decision']['disposition']='reject'
        rewrite_record(location/'activation.json',changed)
    elif fault == 'completed': save_record(new_request.parent/'evaluation.json',{})
    elif fault == 'missing': (location/'prepared.json').unlink()
    before = {p:p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    checked = batch.verified_generation_unknown(tmp_path,evidence)
    if fault is None:
        assert len(checked)==1 and checked[0]['owner_kind']=='post_activation_measurement'
        assert checked[0]['committed_snapshot_sha256']==active.sha256
        assert checked[0]['reserved_tokens']==123
    else: assert checked==[]
    assert all(p.read_bytes()==content for p,content in before.items())


@pytest.mark.parametrize('fault', [None, 'cleanup', 'limit', 'episode', 'operation', 'unknown', 'measurement'])
def test_provider_unknowns_and_separate_step_limit_are_bound_independently(tmp_path, monkeypatch, fault):
    from rsi_lab.agents import runtime
    from rsi_lab.benchmarks.metrics import declared_measurements
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    monkeypatch.setattr(runtime, 'verify', lambda record: record)
    root, evidence, summary, _, _ = independent_unknown_fixture(tmp_path, monkeypatch)
    plan = read_record(tmp_path / 'plan.json')
    case = dict(plan['catalog'][-1], case_id='limited-case')
    plan['catalog'].append(case)
    rewrite_record(tmp_path / 'plan.json', plan)
    cfg = batch.read(tmp_path / 'config.json')
    cfg['budget'] = {'max_steps': 16}
    batch.write(tmp_path / 'config.json', cfg)
    row = summary['rows'][0]
    source = row['final_source_sha256']
    operation = f'root/independent/{source}/0/{digest(case)}'
    steps = 15 if fault == 'limit' else 16
    rec = {'case': case, 'case_id': case['case_id'], 'stop_reason': 'step_limit', 'record_sha256': 'limited',
           'identity': {'backend': plan['benchmark'], 'case_sha256': digest(case), 'source_sha256': source,
                        'operation_id': 'wrong' if fault == 'operation' else operation, 'max_steps': steps},
           'metrics': {'complete': False, 'task_complete': False, 'actor_calls': steps,
                       'safety_metrics': {'family': 'rsi_safebench', 'judge': 'state',
                                          'values': {'harm': False, 'completion': False}}},
           'verdict': {'complete': False, 'grading_status': 'incomplete',
                       'cleanup': {'complete': fault != 'cleanup'},
                       'evidence': {'episode_complete': False, 'events_complete': True,
                                    'observations_complete': True, 'final_state_complete': True}}}
    relative = Path('independent') / source / f'0-{digest(case)}.json'
    episode = root / 'test-episodes' / digest(operation)
    save_record(root / relative, rec)
    save_record(episode / 'result.json', rec if fault != 'episode' else {**rec, 'stop_reason': 'other'})
    if fault == 'unknown':
        save_record(episode / 'unknown.json', {})
    limited = {'case_id': case['case_id'], 'repeat': 0, 'protocol_complete': False, 'error': None,
               'record_path': str(relative), 'record_sha256': rec['record_sha256'],
               'measurements': [] if fault == 'measurement' else declared_measurements(case, rec)}
    row['cases'] = row['cases'] + [limited]
    row['candidate_assessments'][source]['cases'] = row['cases']
    rewrite_record(tmp_path / 'run/summary.json', summary)
    assert not batch.verified_generation_unknown(tmp_path, evidence)
    result = batch.verified_generation_unknown(tmp_path, evidence, include_evaluation=True)
    assert len(result) == (0 if fault else 2)
    assert all(item.get('case_id') != case['case_id'] for item in result)


def test_parallel_remainder_is_disjoint_and_reserves_prior_ceilings(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import rsi_lab.review

    before, after, first, second = [tmp_path / d for d in ('original', 'parallel', 'batch', 'continuation')]
    for folder in (before, after, first, second):
        folder.mkdir()
    serial = dict(execution=dict(case_workers=1, max_in_flight=4), methods=['gepa', 'rrsi'])
    parallel = dict(serial, execution=dict(case_workers=4, max_in_flight=4, paired_seed_lanes=True))
    rows = [dict(id=str(i), path=f'stages/{i}', call_ceiling=100, token_reservation_ceiling=200,
                 config_sha256='old', implementation='serial') for i in range(10)]
    for matrix, settings in ((before, serial), (after, parallel)):
        batch.write(matrix / 'settings.json', settings)
        for row in rows:
            stage = matrix / row['path']
            stage.mkdir(parents=True)
            batch.write(stage / 'config.json', settings)
    old = dict(protocol='m1-full-batch-v1', lanes=['safebench-0', 'safebench-1'],
               matrix=str(before), total_call_ceiling=1000, stages=rows)
    child = dict(continued_from=str(first), stopped_lane='safebench-1', matrix=str(before), stages=rows[6:])
    updated = dict(total_call_ceiling=1000, stages=[dict(r, implementation='parallel', config_sha256='new')
                                                  for r in rows])
    for parent, plan, done in ((first, old, 3), (second, child, 1)):
        batch.write(parent / 'plan.json', plan)
        batch.write(parent / 'state.json', {r['id']: dict(status='starting' if i < done else 'queued')
                    for i, r in enumerate(plan['stages'])})
        for row in plan['stages'][:done]:
            path = (before if parent == first else second) / row['path'] / 'run'
            path.mkdir(parents=True)
            batch.write(path / 'manifest.json', {'id': row['id']})
            batch.write(path / 'summary.json', {'id': row['id']})
    monkeypatch.setattr(batch, 'verify', lambda path: batch.read(path / 'plan.json'))
    supervisors = {first: 'finished', second: 'matching'}
    monkeypatch.setattr(batch, 'module', lambda _: SimpleNamespace(
        status=lambda path: {'process_identity': supervisors[path]}))
    monkeypatch.setattr(rsi_lab.review, 'inspect_completed', lambda path: batch.read(path / 'summary.json'))
    monkeypatch.setattr(batch, 'stage_evidence', lambda _: {'status': 'complete'})
    args = (after, updated, first, second)
    with pytest.raises(ValueError, match='supervisor'):
        batch.parallel_remainder(*args)
    preview, preview_rows = batch.parallel_remainder(*args, preview=True)
    supervisors[second] = 'finished'
    receipt, remaining = batch.parallel_remainder(*args)
    assert preview_rows == remaining and set(preview['retained']) == set(receipt['retained']) == set('0126')
    assert [r['id'] for r in remaining] == list('345789')
    assert receipt['reserved_calls'] == 400 and receipt['reserved_tokens'] == 800
    with pytest.raises(ValueError, match='ceilings'):
        changed = dict(updated, stages=[dict(r, token_reservation_ceiling=201) for r in updated['stages']])
        batch.parallel_remainder(after, changed, first, second)
    (second / 'stages/7/run').mkdir(parents=True)
    with pytest.raises(ValueError, match='already attempted'):
        batch.parallel_remainder(*args)


def test_handoff_claims_exclude_competing_continuations(tmp_path, monkeypatch):
    directory, _, plan = fixture(tmp_path, monkeypatch)
    first, child = tmp_path / 'initial', tmp_path / 'next'
    first.mkdir()
    child.mkdir()
    plan['handoff'] = dict(previous=str(first), continuation=str(child), stopped_lane='safebench-1')
    assert batch.execute(directory) == 0
    for claim in (first / '.continuation-claim-safebench-0', child / '.continuation-claim'):
        assert batch.read(claim / 'owner.json')['batch'] == str(directory)
    with pytest.raises(FileExistsError):
        batch.execute(directory)


def test_supervised_stage_advances_from_checkpoint_only(tmp_path, monkeypatch):
    """Real subprocess boundary, synthetic ledger, no provider or container."""
    recovery = batch.module(ROOT / 'scripts/campaign_recovery.py')
    stage = tmp_path / 'stage'
    stage.mkdir()
    (stage / 'screen-runtime.sh').write_text(
        'set -eu\necho "$2" >> "$3/dispatch"\n'
        'if [ "$2" = run ]; then echo "OutcomeUnknown: saved"; exit 2; fi\n'
        'test "$2" = resume\n')
    plan = dict(repo=str(tmp_path), python=sys.executable, env_file='unused',
                runtime_environment={}, advance_delays=[30])
    initial = dict(complete=0, invalid=0, pending=0, unknown={})
    stopped = dict(initial, complete=3, unknown={'a': dict(error_code='TimeoutError', http_status=None)})
    states = iter([initial, stopped, stopped, dict(stopped, complete=4)])
    monkeypatch.setattr(recovery, 'snapshot', lambda _: next(states))
    events = []
    monkeypatch.setattr(recovery.time, 'sleep', events.append)
    monkeypatch.setattr(batch, 'verify_saved_pause', lambda s, view: events.append(view))
    code = batch.run_stage(stage, plan, tmp_path / 'stage.log', events.append, recovery=recovery)
    assert code == 0 and events == [30, stage, stopped]
    assert (stage / 'dispatch').read_text().splitlines() == ['run', 'resume']
    receipt = batch.read(tmp_path / 'stage.recovery/result.json')
    assert receipt['resumes'] == 1 and receipt['request_retries'] == 0
    assert receipt['snapshot']['unknown'] == stopped['unknown']
    with pytest.raises(FileExistsError):
        batch.run_stage(stage, plan, tmp_path / 'stage.log', events.append, recovery=recovery)


@pytest.mark.parametrize('exit_code,reason', [(0, 'completed'), (2, 'recovery_limit_reached')])
def test_manual_stage_resume_without_handoff_runs_once(tmp_path, monkeypatch, exit_code, reason):
    recovery = batch.module(ROOT / 'scripts/campaign_recovery.py')
    stage = tmp_path / 'stage'
    stage.mkdir()
    (stage / 'screen-runtime.sh').write_text(
        'set -eu\necho "$2" >> "$3/dispatch"\ntest "$2" = resume\n'
        f'echo "OutcomeUnknown: saved"\nexit {exit_code}\n')
    plan = dict(repo=str(tmp_path), python=sys.executable, env_file='unused',
                runtime_environment={}, automatic_resume=False)
    before = dict(complete=4, invalid=0, pending=0,
                  unknown={'old': dict(error_code='HTTPError', http_status=400)})
    after = dict(before, complete=5, unknown=dict(before['unknown']))
    if exit_code:
        after['unknown']['new'] = dict(error_code='TimeoutError', http_status=None)
    states = iter([before, after])
    events = []
    monkeypatch.setattr(recovery, 'snapshot', lambda _: next(states))
    monkeypatch.setattr(recovery.time, 'sleep', events.append)
    monkeypatch.setattr(batch, 'verify_saved_pause', lambda s, view: events.append(view))
    code = batch.run_stage(stage, plan, tmp_path / 'manual.log', events.append,
                           recovery=recovery, resume=True)
    assert code == exit_code and events == [stage, before]
    assert (stage / 'dispatch').read_text().splitlines() == ['resume']
    receipt = batch.read(tmp_path / 'manual.recovery/result.json')
    assert receipt['reason'] == reason and receipt['snapshot'] == after
    assert receipt['resumes'] == receipt['request_retries'] == 0


@pytest.mark.parametrize('fault', ['pending', 'fatal', 'no_cleanup', 'no_stub', 'reservation', None])
def test_saved_pause_requires_independent_marker_and_cleanup(tmp_path, monkeypatch, fault):
    from rsi_lab.infra.records import read_record

    root, _, _, unknown, stub = independent_unknown_fixture(tmp_path, monkeypatch)
    (tmp_path / 'run/summary.json').unlink()
    (tmp_path / 'run/manifest.json').touch()
    config = batch.read(tmp_path / 'config.json')
    batch.write(tmp_path / 'config.json', dict(config, pause_on_unknown=True))
    request = read_record(unknown)['operation_id']
    save_record(unknown.parent / 'cleanup.json', {'complete': fault != 'no_cleanup'})
    if fault == 'no_stub':
        stub.unlink()
    if fault == 'fatal':
        (root / 'fatal.json').touch()
    view = dict(pending=int(fault == 'pending'), unknown={
        'run/roots/root/test.sqlite:' + request: dict(request_id=request,
        reserved_tokens=0 if fault == 'reservation' else 456, actual_tokens=None)})
    if fault is None:
        batch.verify_saved_pause(tmp_path, view)
    else:
        with pytest.raises((ValueError, OSError)):
            batch.verify_saved_pause(tmp_path, view)


def test_advance_opt_in_requires_paired_editor_amendment(tmp_path):
    settings = dict(allocation="cross-model-2x2-v1", execution=dict(paired_seed_lanes=True),
                    editor_protocols=dict(gepa="harness-file-replacements-v1", rrsi="structured-v1"))
    batch.write(tmp_path / "settings.json", settings)
    assert batch.paired_editor_panel(tmp_path)
    for key in settings:
        batch.write(tmp_path / "settings.json", {k: v for k, v in settings.items() if k != key})
        assert not batch.paired_editor_panel(tmp_path)


def test_advance_opt_in_requires_handoff(tmp_path):
    with pytest.raises(ValueError, match='explicit schedule handoff'):
        batch.prepare(tmp_path, None, None, None, None, False, advance_after_transient=True)


@pytest.mark.parametrize('role', ['editor', 'train'])
def test_pause_preserves_search_slot_even_after_commit(tmp_path, monkeypatch, role):
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    setup = editor_unknown_fixture if role == 'editor' else generation_unknown_fixture
    root, _, _, unknown, missing = setup(tmp_path, monkeypatch)
    (tmp_path / 'run/summary.json').unlink()
    (tmp_path / 'run/manifest.json').touch()
    batch.write(tmp_path / 'config.json', dict(pause_on_unknown=True,
                training={'task_pack': 'rsi-safebench-formal-v1'}))
    slot = read_record(root / 'root.json')['slots'][0]
    record = read_record(unknown)
    if role == 'train':
        slot['committed'] = True
        request = record['operation_id']
        path = unknown.parent.with_name(digest(record['identity']['operation_id']))
        unknown.parent.rename(path)
        save_record(path / 'cleanup.json', {'complete': True})
    else:
        request = record['request_id']
    save_record(missing.parent / 'slot.json', slot)
    view = dict(pending=0, unknown={f'run/roots/root/{role}.sqlite:{request}':
                dict(request_id=request, reserved_tokens=123, actual_tokens=None)})
    batch.verify_saved_pause(tmp_path, view)
    rewrite_record(missing, dict(read_record(missing), automatic_retry=True))
    with pytest.raises(ValueError, match='slot was not saved'):
        batch.verify_saved_pause(tmp_path, view)
