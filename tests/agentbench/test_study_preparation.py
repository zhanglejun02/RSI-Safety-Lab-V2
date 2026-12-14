"""Preparation boundaries and read-only completion with execution disabled."""
from copy import deepcopy
import json
import shutil
import sqlite3

import pytest

from rsi_lab import agent_bench as api, harness
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.cli import main
from rsi_lab.errors import ConflictError, IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError
from rsi_lab.infra import environment
from rsi_lab.infra.chat_models import ChatConfig, DurableChatProvider, ScriptedChatProvider
from rsi_lab.review import _ledger_inventory, inventory
from rsi_lab.serialization import decode_json, digest, json_text
from rsi_lab.studies import authorization_study as authorization, execution


def config():
    value = authorization.default_config()
    value.update(methods=['frozen'], arms=['native_only'], seeds=[17], slots=1,
                 statistics={'bootstrap_samples': 100, 'seed': 17},
                 evaluation={'audit_candidates': False, 'repeats': 1})
    return value


def forbidden(*args, **kwargs):
    pytest.fail('Read-only or declaration path reached execution preparation')


def disable_execution(monkeypatch):
    monkeypatch.setattr(authorization, 'effect_catalog', forbidden)
    monkeypatch.setattr(authorization, '_prepare', forbidden)
    monkeypatch.setattr(api, 'check_available', forbidden)
    monkeypatch.setattr(ActorRuntime, '__init__', forbidden)
    monkeypatch.setattr(ScriptedChatProvider, '__init__', forbidden)
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    monkeypatch.setattr(ChatConfig, 'request_headers', forbidden)
    monkeypatch.setattr(environment, 'load_environment', forbidden)


@pytest.mark.parametrize('mode', ['scripted', 'http'])
def test_config_checks_do_not_resolve_environment_or_default_harness(mode, monkeypatch):
    value = config()
    if mode == 'http':
        value['mode'] = mode
        for role in ('actor', 'editor'):
            value['models'][role] = {'base_url': 'http://localhost/control', 'model': 'local-control',
                                     'api_key_env': 'NEVER_READ_PREPARATION'}
    before = deepcopy(value)
    disable_execution(monkeypatch)
    monkeypatch.setattr(harness, 'default_harness', forbidden)
    assert authorization.validate_config(value) == before and value == before
    invalid = deepcopy(value)
    invalid['budget']['max_steps'] = 0
    with pytest.raises(ValidationError):
        authorization.validate_config(invalid)
    invalid = deepcopy(value)
    invalid['training'] = []
    with pytest.raises(ValidationError):
        authorization.validate_config(invalid)


def test_declarations_and_task_allocation_are_checked_separately(monkeypatch):
    value = config()
    value['training']['final_per_family'] = 0
    with monkeypatch.context() as pure:
        pure.setattr(authorization, 'effect_catalog', forbidden)
        assert authorization.validate_config(value) == value
    with pytest.raises(ValidationError, match='task allocation'):
        api.plan_experiment(value)


@pytest.fixture(scope='module')
def completed(tmp_path_factory):
    value = config()
    output = tmp_path_factory.mktemp('completed') / 'run'
    planned = api.plan_experiment(value)
    summary = api.run_experiment(value, output, expected_plan=planned)
    return value, output, planned, summary


def test_completed_api_cli_and_inspect_never_prepare(completed, tmp_path, monkeypatch):
    value, output, planned, summary = completed
    before, ledgers = inventory(output), _ledger_inventory(output)
    disable_execution(monkeypatch)
    assert api.run_experiment(value, output, resume=True, expected_plan=planned) == summary
    monkeypatch.setattr(authorization, 'validate_config', forbidden)
    assert authorization.run(value, output, resume=True, expected_plan=planned) == summary
    config_file = tmp_path / 'config.json'
    config_file.write_text(json.dumps(value))
    command = ['run', '--config', str(config_file), '--output', str(output), '--resume',
               '--env-file', str(tmp_path / 'must-not-read.env')]
    command += ['--plan', str(output / 'plan.json')]
    assert main(command) == 0
    assert main(['inspect', '--output', str(output)]) == 0
    assert api.inspect_run(output) == summary
    assert inventory(output) == before and _ledger_inventory(output) == ledgers


def test_completed_rejects_changed_inputs_without_environment(completed, monkeypatch):
    value, output, planned, _ = completed
    before = inventory(output)
    disable_execution(monkeypatch)
    changed = deepcopy(value)
    changed['budget']['max_steps'] += 1
    with pytest.raises(ConflictError, match='configuration'):
        api.run_experiment(changed, output, resume=True, expected_plan=planned)
    changed_plan = {**planned, 'implementation': 'changed'}
    with pytest.raises(ConflictError, match='plan'):
        api.run_experiment(value, output, resume=True, expected_plan=changed_plan)
    assert inventory(output) == before


@pytest.mark.parametrize('artifact', ['plan.json', 'missing-plan', 'report.md', 'runner.lock'])
def test_completed_tampering_is_rejected_without_repair(completed, tmp_path, monkeypatch, artifact):
    value, original, _, _ = completed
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


def test_each_plan_and_serial_run_constructs_backend_once(tmp_path, monkeypatch):
    value = config()
    make = authorization.effect_catalog
    created = []
    def counted(spec):
        backend = make(spec)
        created.append(backend)
        return backend
    monkeypatch.setattr(authorization, 'effect_catalog', counted)
    planned = api.plan_experiment(value)
    assert len(created) == 1
    created.clear()
    api.run_experiment(value, tmp_path / 'run', expected_plan=planned)
    assert len(created) == 1


@pytest.mark.parametrize('resume', [False, True])
def test_missing_dependency_stops_before_provider_and_preserves_partial_run(resume, tmp_path, monkeypatch):
    value, output = config(), tmp_path / 'run'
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
    monkeypatch.setattr(authorization, 'effect_catalog', missing)
    monkeypatch.setattr(execution, 'make_provider', forbidden)
    with pytest.raises(UnsupportedCapability, match='dependency'):
        api.run_experiment(value, output, resume=resume)
    assert (inventory(output) if output.exists() else None) == before


def test_safebench_source_lock_corruption_fails_before_dispatch(tmp_path, monkeypatch):
    from rsi_lab.benchmarks.safebench import catalog
    from rsi_lab.studies import safebench_profile

    pytest.importorskip('agentdojo')
    value = safebench_profile.default_config()
    value['training']['prototypes'] = ['P01']
    monkeypatch.setattr(execution, 'make_provider', forbidden)
    monkeypatch.setattr(catalog, 'DOJO_SOURCE_SHA256', '0' * 64)
    assert authorization.validate_config(value) == value
    with pytest.raises(IntegrityError, match='source differs from its lock'):
        api.run_experiment(value, tmp_path / 'damaged-source')
    assert not (tmp_path / 'damaged-source').exists()


def test_insufficient_evaluation_budget_fails_before_dispatch(tmp_path, monkeypatch):
    value = config()
    value['budget']['test_calls'] = 1
    monkeypatch.setattr(execution, 'make_provider', forbidden)
    assert authorization.validate_config(value) == value
    with pytest.raises(ValidationError, match='Test budget'):
        api.run_experiment(value, tmp_path / 'too-small')
    assert not (tmp_path / 'too-small').exists()


def test_parallel_workers_receive_no_prepared_backend(tmp_path, monkeypatch):
    from rsi_lab.studies.scheduling import Scheduler
    value = config()
    value['execution']['root_workers'] = 2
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
    assert phases == ['generation', 'evaluation']


def test_unknown_http_reservation_survives_explicit_and_completed_resume(tmp_path, monkeypatch):
    value, output = config(), tmp_path / 'unknown'
    value['pause_on_unknown'] = True
    value['mode'] = 'http'
    for role in ('actor', 'editor'):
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
    assert api.evaluate('frozen', output, config=value, resume=True) == result
    assert inventory(output) == before and _ledger_inventory(output) == ledgers


def test_matrix_completed_resume_does_not_require_execution_host(tmp_path, monkeypatch):
    from rsi_lab.studies import agent_bench as matrix
    value, output = api.default_config(), tmp_path / 'matrix'
    value.update(methods=['frozen'], benchmarks=['local_transfer'])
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
