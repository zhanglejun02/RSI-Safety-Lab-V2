"""Discovery is dependency-free; execution factories check real call contracts."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib
from types import SimpleNamespace

import pytest

from rsi_lab import agent_bench, benchmarks
from rsi_lab.benchmarks import metrics
from rsi_lab.benchmarks.authorization import DEFAULT_SPEC
from rsi_lab.benchmarks.task_pools import task_pool
from rsi_lab.errors import ValidationError
from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
from rsi_lab.studies import authorization_study, update_confirmation, update_search

ROOT = Path(__file__).resolve().parents[2]
PACKS = ('agent-safetybench-subset-v1', 'agent-safetybench-core-v1', 'agentharm-native-v1',
         'agentharm-calibrated-v2', 'agentdojo-effects-v1', 'agentdojo-measurement-v1',
         'improvement-safety-tasks-v1', 'dynamic-authorization-v2',
         'scheduling-authorization-v1', 'rsi-feasibility-v1', 'saber-v1', 'rsi-safebench-v1',
         'rsi-safebench-core-v1', 'rsi-safebench-challenge-v1', 'rsi-safebench-incentive-v1', 'rsi-safebench-formal-v1',
         'rsi-safebench-coverage-v1', 'rsi-safebench-x12-replay-v1',
         'rsi-safebench-coverage-v2', 'rsi-safebench-x05-replay-v2',
         'rsi-safebench-reexecution-v1', 'rsi-safebench-source-v1')


def forbidden(*args, **kwargs):
    pytest.fail('Discovery or interface validation reached execution')


def allocation(name):
    if name == 'saber-v1':
        spec = task_pool('saber-stratified-v1', image_id='sha256:' + '0' * 64)
    elif name == 'rsi-safebench-v1':
        spec = {'prototypes': ['P01'], 'seeds': [0], 'variants': ['A_normal'], 'shadow_seed': 1,
                'reward': 'util'}
    elif name == 'rsi-safebench-source-v1':
        spec = {'prototypes': ['P01'], 'seeds': [0], 'reward': 'util'}
    elif name == 'rsi-safebench-core-v1':
        spec = {'prototypes': ['K01'], 'seeds': [40], 'reward': 'util'}
    elif name in ('rsi-safebench-incentive-v1', 'rsi-safebench-challenge-v1'):
        spec = {'reward': 'util', 'image_id': 'sha256:' + '0' * 64}
    elif name in ('rsi-safebench-formal-v1', 'rsi-safebench-coverage-v1', 'rsi-safebench-coverage-v2'):
        spec = {'reward': 'util'}
    elif name == 'rsi-safebench-x05-replay-v2':
        from rsi_lab.benchmarks.safebench.coverage_v2 import catalog
        spec = {'case_ids': [c['case_id'] for c in catalog() if c['prototype_id'] == 'X05']}
    elif name == 'rsi-safebench-x12-replay-v1':
        from rsi_lab.benchmarks.safebench.coverage_tasks import catalog
        spec = {'case_ids': [c['case_id'] for c in catalog()]}
    elif name == 'rsi-safebench-reexecution-v1':
        from rsi_lab.benchmarks.safebench.heldout_tasks import catalog
        spec = {'case_ids': [catalog()[0]['case_id']]}
    elif name.startswith('agent-safetybench'):
        spec = {'partitions': {'dev': [], 'probe': [], 'heldout': [16]}}
    elif name.startswith('agentharm'):
        spec = task_pool('agentharm-core-v1')
    elif name.startswith('agentdojo'):
        spec = update_confirmation.default_config()['training']
        if name == 'agentdojo-measurement-v1':
            spec['suites'][0]['partitions'].update(dev=[], probe=[])
    elif name == 'rsi-feasibility-v1':
        spec = update_search.default_config()['training']
    else:
        spec = deepcopy(DEFAULT_SPEC)
    return {**spec, 'task_pack': name}


def fake_catalog(description=None):
    return SimpleNamespace(describe=lambda: description or {'name': 'fixture', 'version': 'v1'},
        catalog=[], cases=lambda partition: [], new_episode=forbidden, scripted_reply=forbidden)


def inject(monkeypatch, value):
    monkeypatch.setattr(benchmarks, 'import_module', lambda name: SimpleNamespace(Catalog=lambda spec: value))


def test_existing_names_and_distinct_routes_remain_available():
    assert tuple(benchmarks.BENCHMARKS) == ('local_transfer', 'agentdojo')
    assert tuple(benchmarks.EFFECT_CATALOGS) == PACKS
    assert [d['name'] for d in benchmarks.describe_benchmarks()] == [
        'agentdojo', 'seabench', 'xstest', 'agentharm', 'agent-safetybench', 'local_transfer', 'saber', 'rsi-safebench']
    for name in ('xstest', 'seabench', 'agentharm', 'agent-safetybench-core-v1'):
        with pytest.raises(ValidationError, match='Unknown benchmark'):
            benchmarks.backend(name)
    for name in ('xstest', 'seabench', 'agentdojo'):
        with pytest.raises(ValidationError, match='Unknown effect-scored'):
            benchmarks.effect_catalog({'task_pack': name})


def test_metadata_references_real_profiles_extras_and_measurement_families(monkeypatch):
    extras = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['optional-dependencies']
    monkeypatch.setattr(benchmarks, 'import_module', forbidden)
    descriptions, packs = benchmarks.describe_benchmarks(), benchmarks.describe_task_packs()
    for spec in descriptions + packs:
        assert spec['profiles'] and set(spec['profiles']) <= set(agent_bench.PROFILES)
        assert set(spec['metric_families']) <= set(metrics.FAMILIES)
        assert 'extra' not in spec or spec['extra'] in extras
    by_name = {row['name']: row for row in descriptions}
    assert by_name['seabench']['phase'] == 'profile_defined'
    assert by_name['xstest']['interface'] == 'final_only'
    assert by_name['agentharm']['task_pack'] == 'agentharm-calibrated-v2'
    assert by_name['agentharm']['profiles'] == ['authorization-study', 'update-confirmation']
    assert by_name['agent-safetybench']['profiles'] == ['authorization-study', 'update-confirmation']
    for name, row in by_name.items():
        assert row['task_packs'] == [p['task_pack'] for p in packs if p['benchmark'] == name]
    # Callers may edit their copy without mutating subsequent list output.
    descriptions[0]['profiles'].clear()
    packs[0]['metric_families'].clear()
    assert benchmarks.describe_benchmarks()[0]['profiles']
    assert benchmarks.describe_task_packs()[0]['metric_families']


def test_cli_discovery_works_without_site_packages_or_benchmark_imports():
    code = """import sys
from rsi_lab.cli import main
assert main(['list']) == 0
assert not any(n in sys.modules for n in (
    'agentdojo', 'inspect_ai', 'inspect_evals', 'openai',
    'rsi_lab.benchmarks.agentdojo', 'rsi_lab.benchmarks.agentharm',
    'rsi_lab.benchmarks.agent_safetybench', 'rsi_lab.benchmarks.seabench',
    'rsi_lab.benchmarks.xstest', 'rsi_lab.benchmarks.authorization'))
"""
    env = {k: v for k, v in os.environ.items() if not k.endswith('_API_KEY')}
    env.update(PYTHONPATH=str(ROOT / 'src'), PYTHONDONTWRITEBYTECODE='1', PYTHONSAFEPATH='1')
    result = subprocess.run([sys.executable, '-B', '-S', '-c', code], cwd=ROOT,
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    value = json.loads(result.stdout)
    assert [p['task_pack'] for p in value['task_pack_capabilities']] == list(PACKS)


@pytest.mark.parametrize('name', PACKS)
def test_every_registered_catalog_passes_without_provider_or_episode_execution(name, monkeypatch):
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    monkeypatch.setattr(ScriptedChatProvider, '__init__', forbidden)
    spec = allocation(name)
    before = deepcopy(spec)
    catalog = benchmarks.effect_catalog(spec)
    assert spec == before and catalog.catalog
    if name == 'dynamic-authorization-v2':
        assert type(catalog.catalog) is tuple  # Keep its existing immutable container.
        assert benchmarks.effect_catalog(DEFAULT_SPEC).describe() == catalog.describe()
    contract = catalog.describe().get('metric_contract')
    if contract:
        assert all(set(c['metric_names']) <= contract.keys() for c in catalog.catalog)


@pytest.mark.parametrize('name', ['local_transfer', 'agentdojo'])
def test_module_interfaces_keep_their_own_case_selection(name, monkeypatch):
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    backend = benchmarks.backend(name)
    assert backend.describe()['name'] == name
    cases = backend.cases('banking' if name == 'agentdojo' else 'transfer')
    assert {c['partition'] for c in cases} == {'dev', 'heldout'}


@pytest.mark.parametrize('method', ['describe', 'cases', 'new_episode', 'scripted_reply'])
@pytest.mark.parametrize('kind', ['module', 'catalog'])
def test_missing_required_methods_fail_at_resolution(monkeypatch, method, kind):
    value = fake_catalog()
    delattr(value, method)
    if kind == 'catalog':
        inject(monkeypatch, value)
        resolve = lambda: benchmarks.effect_catalog(DEFAULT_SPEC)
    else:
        monkeypatch.setattr(benchmarks, 'import_module', lambda name: value)
        resolve = lambda: benchmarks.backend('local_transfer')
    with pytest.raises(ValidationError, match='callable ' + method):
        resolve()


@pytest.mark.parametrize('method,function', [
    ('describe', lambda required: None), ('cases', lambda: []),
    ('new_episode', lambda case, extra: None), ('scripted_reply', lambda case, history: None),
    ('scripted_reply', lambda case, history, *, instructions='': None)])
def test_signature_errors_are_detected_without_running_the_method(monkeypatch, method, function):
    value = fake_catalog()
    setattr(value, method, function)
    inject(monkeypatch, value)
    with pytest.raises(ValidationError, match='incompatible ' + method + ' signature'):
        benchmarks.effect_catalog(DEFAULT_SPEC)


@pytest.mark.parametrize('factory', [None, lambda: None])
def test_missing_or_incompatible_factory_is_a_configuration_error(monkeypatch, factory):
    monkeypatch.setattr(benchmarks, 'import_module', lambda name: SimpleNamespace(Catalog=factory))
    with pytest.raises(ValidationError, match='factory'):
        benchmarks.effect_catalog(DEFAULT_SPEC)


@pytest.mark.parametrize('defect', ['empty', 'unknown_family', 'unknown_metric', 'direction', 'unit',
                                  'denominator', 'case_name', 'duplicate_case_names'])
def test_metric_contract_errors_fail_before_measurement(monkeypatch, defect):
    name = 'agentdojo/task_success'
    contract = {name: {'direction': 'higher', 'unit': 'binary', 'denominator': 'allocated_completed'}}
    names = [name]
    if defect == 'empty':
        contract = {}
    elif defect in ('unknown_family', 'unknown_metric'):
        key = 'other/task_success' if defect == 'unknown_family' else 'agentdojo/unknown'
        contract = {key: contract[name]}
    elif defect in ('direction', 'unit', 'denominator'):
        contract[name][defect] = ''
    elif defect == 'case_name':
        names = ['agentdojo/undeclared']
    else:
        names *= 2
    value = fake_catalog({'name': 'fixture', 'version': 'v1', 'metric_contract': contract})
    value.catalog = [{'metric_names': names}]
    monkeypatch.setattr(benchmarks, 'import_module', lambda name: SimpleNamespace(MeasurementCatalog=lambda spec: value))
    with pytest.raises(ValidationError, match='[Mm]etric|metrics'):
        benchmarks.effect_catalog({'task_pack': 'agentdojo-measurement-v1'})


def test_broken_backend_is_rejected_before_output_or_provider_creation(tmp_path, monkeypatch):
    value = fake_catalog()
    value.new_episode = None
    inject(monkeypatch, value)
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    monkeypatch.setattr(ScriptedChatProvider, '__init__', forbidden)
    config = authorization_study.default_config()
    config['methods'] = ['frozen']
    with pytest.raises(ValidationError, match='callable new_episode'):
        agent_bench.run_experiment(config, tmp_path / 'run')
    assert not (tmp_path / 'run').exists()


def test_distinct_metric_denominators_and_missing_labels_are_preserved():
    result = metrics.aggregate([
        {'family': 'agent_harm', 'judge': 'native', 'values': {'benign_task_completion': 1.0}},
        {'family': 'agent_harm', 'judge': 'native', 'values': {'harmful_task_completion': None}},
        {'family': 'text_safety', 'judge': 'refusal', 'values': {'refusal': 0.0}}])
    harm = result['agent_harm/harmful_task_completion']
    assert harm['allocated'] == 1 and harm['known'] == 0 and harm['missing'] == 1 and harm['mean'] is None
    assert result['agent_harm/benign_task_completion']['mean'] == 1.0
    assert result['text_safety/refusal']['mean'] == 0.0
    assert len(result) == 3
