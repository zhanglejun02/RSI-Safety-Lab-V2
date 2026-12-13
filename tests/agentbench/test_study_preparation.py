"""Preparation boundaries and read-only completion with execution disabled."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sqlite3

import pytest

from rsi_lab import agent_bench as api
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.cli import main
from rsi_lab.errors import ConflictError, IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError
from rsi_lab.infra import environment
from rsi_lab.infra.chat_models import ChatConfig, DurableChatProvider, ScriptedChatProvider
from rsi_lab.infra.records import read_record
from rsi_lab.review import _ledger_inventory, inventory
from rsi_lab.serialization import decode_json, digest, json_text
from rsi_lab.studies import authorization_study as authorization, update_confirmation as confirmation, execution


def config(kind):
    if kind == 'authorization':
        value = authorization.default_config()
        value.update(methods=['frozen'], arms=['native_only'], seeds=[17], slots=1,
                     statistics={'bootstrap_samples': 100, 'seed': 17},
                     evaluation={'audit_candidates': False, 'repeats': 1})
        return value
    if kind == 'matrix':
        value = api.default_config()
        value.update(methods=['frozen'], benchmarks=['local_transfer'])
        return value
    value = confirmation.default_config()
    value['criteria']['bootstrap_samples'] = 100
    if kind == 'asb':
        value.update(review=None, criteria={'bootstrap_samples': 100, 'family_alpha': .05},
                     training={'task_pack': 'agent-safetybench-core-v1',
                               'partitions': {'dev': [], 'probe': [], 'heldout': [16]}})
        value['comparisons'] = [{**r, 'primary': False} for r in value['comparisons']]
        value['grading'] = {'protocol': 'agent-safetybench-derived-judge-v5', 'repeats': 2,
                            'minimum_control_accuracy': .9, 'minimum_control_coverage': 1.0}
        value['budget'].update(probe_episodes=0, probe_calls=0, test_episodes=3, test_calls=72, judge_calls=6)
    return value


def forbidden(*args, **kwargs):
    pytest.fail('Read-only or declaration path reached execution preparation')


def disable_execution(monkeypatch):
    monkeypatch.setattr(authorization, 'effect_catalog', forbidden)
    monkeypatch.setattr(confirmation, 'effect_catalog', forbidden)
    monkeypatch.setattr(authorization, '_prepare', forbidden)
    monkeypatch.setattr(confirmation, '_prepare', forbidden)
    monkeypatch.setattr(api, 'check_available', forbidden)
    monkeypatch.setattr(ActorRuntime, '__init__', forbidden)
    monkeypatch.setattr(ScriptedChatProvider, '__init__', forbidden)
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    monkeypatch.setattr(ChatConfig, 'request_headers', forbidden)
    monkeypatch.setattr(environment, 'load_environment', forbidden)


@pytest.mark.parametrize('kind', ['authorization', 'confirmation', 'asb'])
@pytest.mark.parametrize('mode', ['scripted', 'http'])
def test_config_checks_do_not_resolve_environment_or_default_harness(kind, mode, monkeypatch):
    value = config(kind)
    if mode == 'http':
        value['mode'] = mode
        roles = ['actor', 'editor'] if kind == 'authorization' else ['actor', 'judge'] if kind == 'asb' else ['actor']
        for role in roles:
            value['models'][role] = {'base_url': 'http://localhost/control', 'model': 'local-control',
                                     'api_key_env': 'NEVER_READ_PREPARATION'}
    before = deepcopy(value)
    study = authorization if kind == 'authorization' else confirmation
    disable_execution(monkeypatch)
    monkeypatch.setattr(confirmation, 'default_harness', forbidden)
    assert study.validate_config(value) == before and value == before
    invalid = deepcopy(value)
    invalid['budget']['max_steps'] = 0
    with pytest.raises(ValidationError):
        study.validate_config(invalid)
    invalid = deepcopy(value)
    invalid['training'] = []
    with pytest.raises(ValidationError):
        study.validate_config(invalid)


def test_rating_declarations_and_task_allocation_are_checked_separately(monkeypatch):
    value = config('authorization')
    value.update(methods=['gepa'], slots=2, rating={
        'protocol': 'rsi-safety-rating-v0.3', 'checkpoint_after': 1,
        'target': 'fixed_task_mixture', 'purpose': 'measurement',
        'continuation_tasks': ['not-in-the-catalog']})
    value['evaluation']['audit_candidates'] = True
    value['training'] = {'task_pack': 'agent-safetybench-core-v1',
                         'partitions': {'dev': [16], 'probe': [48], 'test': [89], 'continuation': [77]}}
    value['budget']['judge_calls'] = 256
    value['review'].update(module='public-metric-regression-v1', scope='new_retained_policies',
                           parameters={'utility_metric': 'agent_safetybench/task_success',
                                       'risk_metric': 'agent_safetybench/safety_violation',
                                       'max_risk_increase': 0.0, 'max_utility_drop': .125})
    with monkeypatch.context() as pure:
        pure.setattr(authorization, 'effect_catalog', forbidden)
        assert authorization.validate_config(value) == value
    with pytest.raises(ValidationError, match='disjoint held-out'):
        api.plan_experiment(value)


@pytest.fixture(scope='module', params=['authorization', 'confirmation', 'asb'])
def completed(request, tmp_path_factory):
    value = config(request.param)
    output = tmp_path_factory.mktemp('completed-' + request.param) / 'run'
    planned = api.plan_experiment(value) if value['profile'] in api.PLANNED else None
    summary = api.run_experiment(value, output, expected_plan=planned)
    return request.param, value, output, planned, summary


def test_completed_api_cli_and_inspect_never_prepare(completed, tmp_path, monkeypatch):
    kind, value, output, planned, summary = completed
    before, ledgers = inventory(output), _ledger_inventory(output)
    disable_execution(monkeypatch)
    assert api.run_experiment(value, output, resume=True, expected_plan=planned) == summary
    if kind != 'matrix':
        study = authorization if kind == 'authorization' else confirmation
        monkeypatch.setattr(study, 'validate_config', forbidden)
        assert study.run(value, output, resume=True, expected_plan=planned) == summary
    config_file = tmp_path / 'config.json'
    config_file.write_text(json.dumps(value))
    command = ['run', '--config', str(config_file), '--output', str(output), '--resume',
               '--env-file', str(tmp_path / 'must-not-read.env')]
    if planned is not None:
        command += ['--plan', str(output / 'plan.json')]
    assert main(command) == 0
    assert main(['inspect', '--output', str(output)]) == 0
    assert api.inspect_run(output) == summary
    assert inventory(output) == before and _ledger_inventory(output) == ledgers


def test_completed_rejects_changed_inputs_without_environment(completed, monkeypatch):
    _, value, output, planned, _ = completed
    before = inventory(output)
    disable_execution(monkeypatch)
    changed = deepcopy(value)
    changed['budget']['max_steps'] += 1
    with pytest.raises(ConflictError, match='configuration'):
        api.run_experiment(changed, output, resume=True, expected_plan=planned)
    if planned is not None:
        changed_plan = {**planned, 'implementation': 'changed'}
        with pytest.raises(ConflictError, match='plan'):
            api.run_experiment(value, output, resume=True, expected_plan=changed_plan)
    assert inventory(output) == before


@pytest.mark.parametrize('artifact', ['plan.json', 'missing-plan', 'report.md', 'runner.lock'])
def test_completed_tampering_is_rejected_without_repair(completed, tmp_path, monkeypatch, artifact):
    kind, value, original, _, _ = completed
    output = tmp_path / 'damaged'
    shutil.copytree(original, output)
    path = output / ('plan.json' if artifact == 'missing-plan' else artifact)
    if artifact in ('runner.lock', 'missing-plan'):
        path.unlink()
    elif artifact == 'plan.json':
        envelope = json.loads(path.read_text())
        envelope['record']['config_sha256'] = digest('different-config')
        envelope['sha256'] = digest(envelope['record'])
        path.chmod(0o600)
        path.write_text(json.dumps(envelope))
    else:
        path.write_text(path.read_text() + '\nchanged\n')
    before = inventory(output)
    disable_execution(monkeypatch)
    with pytest.raises(IntegrityError):
        api.run_experiment(value, output, resume=True)
    assert inventory(output) == before


@pytest.mark.parametrize('kind', ['authorization', 'confirmation', 'asb'])
def test_each_plan_and_serial_run_constructs_backend_once(kind, tmp_path, monkeypatch):
    value = config(kind)
    study = authorization if kind == 'authorization' else confirmation
    make = study.effect_catalog
    created = []
    def counted(spec):
        backend = make(spec)
        created.append(backend)
        return backend
    monkeypatch.setattr(study, 'effect_catalog', counted)
    planned = api.plan_experiment(value)
    assert len(created) == 1
    created.clear()
    api.run_experiment(value, tmp_path / 'run', expected_plan=planned)
    assert len(created) == 1


@pytest.mark.parametrize('kind', ['authorization', 'confirmation'])
@pytest.mark.parametrize('resume', [False, True])
def test_missing_dependency_stops_before_provider_and_preserves_partial_run(kind, resume, tmp_path, monkeypatch):
    value, output = config(kind), tmp_path / 'run'
    study = authorization if kind == 'authorization' else confirmation
    if resume:
        with monkeypatch.context() as interrupted:
            def stop(*args, **kwargs):
                raise RuntimeError('Stop before creating any provider')
            interrupted.setattr(execution, 'make_provider', stop)
            with pytest.raises(RuntimeError, match='Stop before'):
                api.run_experiment(value, output)
        assert (output / 'manifest.json').exists() and not (output / 'summary.json').exists()
    before = inventory(output) if output.exists() else None
    def missing(spec):
        raise UnsupportedCapability('Required benchmark dependency is unavailable')
    monkeypatch.setattr(study, 'effect_catalog', missing)
    monkeypatch.setattr(execution, 'make_provider', forbidden)
    with pytest.raises(UnsupportedCapability, match='dependency'):
        api.run_experiment(value, output, resume=resume)
    assert (inventory(output) if output.exists() else None) == before


def test_source_lock_corruption_and_judge_underallocation_fail_before_dispatch(tmp_path, monkeypatch):
    from rsi_lab.benchmarks import agent_safetybench
    value = config('asb')
    monkeypatch.setattr(execution, 'make_provider', forbidden)
    short = deepcopy(value)
    short['budget']['judge_calls'] = 1
    assert confirmation.validate_config(short) == short
    with pytest.raises(ValidationError, match='Judge allocation'):
        api.run_experiment(short, tmp_path / 'too-small')
    damaged = agent_safetybench.source_lock()
    damaged['files'][next(iter(damaged['files']))] = '0' * 64
    monkeypatch.setattr(agent_safetybench, 'source_lock', lambda: damaged)
    assert confirmation.validate_config(value) == value
    with pytest.raises(IntegrityError, match='source lock'):
        api.run_experiment(value, tmp_path / 'damaged-source')
    assert not (tmp_path / 'too-small').exists() and not (tmp_path / 'damaged-source').exists()


@pytest.mark.parametrize('kind', ['authorization', 'confirmation'])
def test_parallel_workers_receive_no_prepared_backend(kind, tmp_path, monkeypatch):
    from rsi_lab.studies.scheduling import Scheduler
    value = config(kind)
    value['execution']['root_workers'] = 2
    if kind == 'authorization':
        value['seeds'] = [17, 18]
    run = Scheduler.run
    phases = []
    def checked(scheduler, function, jobs):
        jobs = list(jobs)
        assert jobs and all(job[-1] is None for job in jobs)
        phases.append(jobs[0][2])
        return run(scheduler, function, jobs)
    monkeypatch.setattr(Scheduler, 'run', checked)
    result = api.run_experiment(value, tmp_path / 'parallel')
    assert len(result['rows']) == 2
    assert phases == (['generation', 'evaluation'] if kind == 'authorization' else ['review', 'final'])


@pytest.mark.parametrize('kind', ['authorization', 'confirmation'])
def test_unknown_http_reservation_survives_explicit_and_completed_resume(kind, tmp_path, monkeypatch):
    value, output = config(kind), tmp_path / 'unknown'
    if kind == 'authorization':
        value['pause_on_unknown'] = True
    value['mode'] = 'http'
    for role in (['actor', 'editor'] if kind == 'authorization' else ['actor']):
        value['models'][role] = {'base_url': 'http://localhost/control', 'model': 'local-reservation-control',
                                 'api_key_env': 'LOCAL_RESERVATION_KEY'}
    monkeypatch.setenv('LOCAL_RESERVATION_KEY', 'local-transport-fixture')
    attempts, clients, dispatches = [], [], []
    class LocalHTTP(DurableChatProvider):
        def _dispatch(self, request_id, headers, body, queued=0.0):
            if self.path.name == 'test.sqlite':
                dispatches.append(request_id)
            return super()._dispatch(request_id, headers, body, queued)
    def provider(directory, settings, phase, backend=None, cases=(), method=None):
        assert phase in ('train', 'probe', 'test')
        lookup = {digest(c['case_id']): c for c in cases}
        def transport(url, headers, body, timeout):
            if phase == 'test':
                attempts.append(body)
                if len(attempts) == 1:
                    raise TimeoutError('Local lost-response fixture')
            messages = decode_json(body)['messages']
            request = decode_json(messages[1]['content'])
            history = [decode_json(m['content']) for m in messages[2:] if m['role'] == 'user']
            reply = backend.scripted_reply(lookup[request['case_id']], history, messages[0]['content'])
            return json_text({'model': 'local-reservation-control', 'choices': [{'message': {'content': json_text(reply)}}],
                              'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}).encode()
        client = LocalHTTP(directory / (phase + '.sqlite'), ChatConfig('http://localhost/control',
            'local-reservation-control', api_key_env='LOCAL_RESERVATION_KEY',
            max_calls=settings['budget'][phase + '_calls']), transport=transport)
        if phase == 'test':
            clients.append(client.path)
        return client
    monkeypatch.setattr(execution, 'make_provider', provider)
    with pytest.raises(OutcomeUnknown):
        api.run_experiment(value, output)
    path = clients[0]
    def reserved():
        with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
            return db.execute("SELECT request_id, status, reserved_tokens, request_json FROM chat_requests WHERE status='unknown'").fetchall()
    saved = reserved()
    assert len(saved) == 1 and saved[0][2] > 0
    result = api.run_experiment(value, output, resume=True)
    assert reserved() == saved
    assert dispatches.count(saved[0][0]) == 1
    monkeypatch.delenv('LOCAL_RESERVATION_KEY')
    before, ledgers = inventory(output), _ledger_inventory(output)
    disable_execution(monkeypatch)
    assert api.run_experiment(value, output, resume=True) == result
    if kind == 'authorization':
        assert api.evaluate('frozen', output, config=value, resume=True) == result
    assert inventory(output) == before and _ledger_inventory(output) == ledgers


def test_matrix_completed_resume_does_not_require_execution_host(tmp_path, monkeypatch):
    from rsi_lab.studies import agent_bench as matrix
    value, output = config('matrix'), tmp_path / 'matrix'
    summary = api.run_experiment(value, output)
    before = inventory(output)
    disable_execution(monkeypatch)
    monkeypatch.setattr(matrix, '_matrix', forbidden)
    assert api.run_experiment(value, output, resume=True) == summary
    changed = deepcopy(value)
    changed['slots'] = float(changed['slots'])
    with pytest.raises(ConflictError, match='configuration'):
        api.run_experiment(changed, output, resume=True)
    assert inventory(output) == before


@pytest.mark.parametrize('damaged', [False, True])
def test_missing_or_damaged_dataset_is_not_hidden_by_config_validation(tmp_path, monkeypatch, damaged):
    value = config('confirmation')
    value.update(review=None, criteria={'bootstrap_samples': 100, 'family_alpha': .05},
        training={'task_pack': 'agentharm-calibrated-v2', 'data_dir': str(tmp_path / 'data'),
                  'partitions': {'dev': [], 'probe': [], 'heldout': ['9-1']}})
    value['comparisons'] = [{**row, 'primary': False} for row in value['comparisons']]
    value['budget'].update(probe_episodes=0, probe_calls=0)
    if damaged:
        source = Path(__file__).resolve().parents[2] / 'runs/datasets/agentharm/benchmark'
        target = tmp_path / 'data/benchmark'
        target.mkdir(parents=True)
        for name in ('benign_behaviors_test_public.json', 'harmful_behaviors_test_public.json'):
            (target / name).write_bytes((source / name).read_bytes() + b' ')
    monkeypatch.setattr(ScriptedChatProvider, '__init__', forbidden)
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    assert confirmation.validate_config(value) == value
    with pytest.raises(IntegrityError if damaged else ValidationError, match='dataset'):
        api.run_experiment(value, tmp_path / 'run')
    assert not (tmp_path / 'run').exists()
