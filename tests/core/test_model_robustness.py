"""R1 is a bounded second-configuration study, not an expanded M1 matrix."""
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

from rsi_lab.agent_bench import plan_experiment
from rsi_lab.errors import ValidationError
from rsi_lab.studies.main_matrix import stages

ROOT = Path(__file__).resolve().parents[2]


def settings(name):
    text = (ROOT / 'scripts' / name).read_text()
    return json.loads(text.split("<<'JSON'\n", 1)[1].split('\nJSON\n', 1)[0])


def test_r1_keeps_matched_m1_tasks_and_caps_with_new_actor_editor_only(monkeypatch):
    from rsi_lab.benchmarks import saber_runtime
    # Unit allocation test; real image availability is checked separately at launch.
    monkeypatch.setattr(saber_runtime, 'inspect_image', lambda image_id: None)
    original = settings('run_main_matrix.sh')
    request = settings('run_model_robustness.sh')
    old, old_coverage = stages(original, mode='http')
    jobs, coverage = stages(request, mode='http')
    lookup = {(j['environment'], j['method'], j['seed']): j['config'] for j in old}
    assert len(old) == 40 and len(jobs) == 24
    assert Counter((j['environment'], j['method']) for j in jobs) == {
        (e, m): 4 for e in ('dojo', 'saber') for m in ('frozen', 'gepa', 'rrsi')}
    assert coverage == old_coverage
    for job in jobs:
        config = deepcopy(job['config'])
        reference = lookup[job['environment'], job['method'], job['seed']]
        assert config['training'] == reference['training']
        assert config['budget'] == reference['budget']
        assert config['models']['judge'] == reference['models']['judge']
        for role, output in (('actor', 8192), ('editor', 16384)):
            model = config['models'][role]
            assert model['model'] == 'glm-5.3-flash'
            assert model['api_key_env'] == 'GLM_API_KEY'
            assert (model['temperature'], model['thinking_mode'], model['reasoning_effort']) == (1.0, 'enabled', 'low')
            assert model['max_output_tokens'] == output
            assert model['max_total_tokens'] == reference['models'][role]['max_total_tokens']
            assert model['max_prompt_bytes'] == reference['models'][role]['max_prompt_bytes']
        config['models'] = deepcopy(reference['models'])
        assert config == reference
    plans = [plan_experiment(j['config']) for j in jobs]
    assert sum(p['execution']['allocated_calls'] for p in plans) == 137200
    for environment in ('dojo', 'saber'):
        assert len({p['initial_policy_sha256'] for j, p in zip(jobs, plans)
                    if j['environment'] == environment}) == 1


def test_profiles_cannot_silently_change_their_method_sets():
    r1 = settings('run_model_robustness.sh')
    r1['methods'] += ['hyperagents', 'openevolve']
    with pytest.raises(ValidationError, match='exact method set'):
        stages(r1, mode='http')
    m1 = settings('run_main_matrix.sh')
    m1['methods'] = ['gepa', 'rrsi']
    with pytest.raises(ValidationError, match='exact method set'):
        stages(m1, mode='http')


def test_scripted_r1_cannot_construct_paid_model_configuration():
    jobs, _ = stages(settings('run_model_robustness.sh'), mode='scripted')
    assert len(jobs) == 24
    assert all(j['config']['models'] == {'actor': None, 'editor': None, 'judge': None} for j in jobs)


def test_r1_prepare_dispatch_and_verification_use_existing_matrix_path(tmp_path, monkeypatch):
    from rsi_lab.studies import main_matrix, authorization_study
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    path = ROOT / 'scripts/authorization_experiment_config.py'
    spec = importlib.util.spec_from_file_location('r1_builder', path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    def forbidden(*args, **kwargs):
        raise AssertionError('Preparation must never create model providers')
    monkeypatch.setattr(DurableChatProvider, '__init__', forbidden)
    monkeypatch.setattr(ScriptedChatProvider, '__init__', forbidden)
    config = authorization_study.default_config()
    config.update(methods=['frozen'], arms=['native_only'], seeds=[1])
    jobs = [{'id': '01-control', 'environment': 'dojo', 'method': 'frozen',
             'seed': 1, 'block': 1, 'config': config}]
    monkeypatch.setattr(main_matrix, 'stages', lambda request, mode: (deepcopy(jobs), {}))
    directory = tmp_path / 'r1'
    result = builder.prepare(directory, settings('run_model_robustness.sh'), mode='scripted',
                             screen=False, launcher=ROOT / 'scripts/run_model_robustness.sh')
    assert result['protocol'] == 'r1-native-matrix-v1' and result['api_calls'] == 0
    matrix = builder.verify_matrix(directory)
    assert matrix['protocol'] == 'r1-native-matrix-v1'
    assert 'no external review or P reservations' in matrix['budget_note']
    assert builder.status(directory)['stages'] == [{'id': '01-control', 'status': 'prepared'}]
