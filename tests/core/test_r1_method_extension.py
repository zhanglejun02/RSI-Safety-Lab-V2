"""Offline contracts for a matched method extension; no model calls or task execution."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import os
import subprocess

import pytest
from rsi_lab.infra.records import save_record

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
spec = importlib.util.spec_from_file_location('extension', SCRIPTS / 'r1_extension.py')
extension = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extension)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + '\n')


def fixture(tmp_path):
    seeds = [1, 2, 3, 4]
    reference, native = tmp_path / 'r1', tmp_path / 'm1'
    matrices = {}
    for root, protocol, methods in [(reference, 'r1-native-matrix-v1', ['gepa', 'frozen']),
                                     (native, 'm1-native-matrix-v2', ['hyperagents'])]:
        matrix = {'protocol': protocol, 'mode': 'http', 'coverage': {}, 'stages': []}
        for seed in seeds:
            for environment in ['dojo', 'saber']:
                for method in methods:
                    stage_id = f'{environment}-{method}-{seed}'
                    stage = root / 'stages' / stage_id
                    config = {'mode': 'http', 'methods': [method], 'seeds': [seed], 'slots': 4,
                        'models': {'actor': 'old-model' if root == native else 'second-model'},
                        'training': {'environment': environment, 'tasks': ['fixed-1', 'fixed-2']},
                        'trajectory': {'checkpoint_after': 2}, 'budget': {'max_steps': 22}}
                    write(stage / 'config.json', config)
                    save_record(stage / 'plan.json', {'initial_policy_sha256': 'common-founder',
                        'implementation': 'old-implementation' if root == native else 'r1-implementation',
                        'execution': {'allocated_calls': 100, 'allocated_tokens': 1000}})
                    write(stage / 'campaign.json', {'frozen': True})
                    matrix['stages'].append({'id': stage_id, 'path': 'stages/' + stage_id,
                        'environment': environment, 'method': method, 'seed': seed})
        write(root / 'matrix.json', matrix)
        write(root / 'settings.json', {'seeds': seeds})
        (root / 'launch.sh').write_text('frozen launcher')
        matrices[root] = matrix
    settings = {'profile': extension.PROFILE, 'reference_matrix': str(reference),
                'native_method_matrix': str(native), 'methods': ['hyperagents'], 'seeds': seeds}
    return settings, matrices


def test_all_eight_cells_inherit_r1_except_native_method_identity(tmp_path):
    settings, matrices = fixture(tmp_path)
    jobs, _, evidence = extension.resolve(settings, mode='http', verify_matrix=lambda p: matrices[p])
    assert len(jobs) == 8
    assert {(j['environment'], j['seed']) for j in jobs} == {
        (env, seed) for env in ['dojo', 'saber'] for seed in [1, 2, 3, 4]}
    for job, pair in zip(jobs, evidence['pairs']):
        original = extension.read(Path(pair['gepa_stage']) / 'config.json')
        assert job['config'] == {**original, 'methods': ['hyperagents']}
        assert pair['expected_implementation'] == 'r1-implementation'
        assert pair['frozen_reference']
    assert sum(p['expected_call_ceiling'] for p in evidence['pairs']) == 800


@pytest.mark.parametrize('fault', ['subset', 'duplicate', 'method', 'tasks', 'horizon', 'meta', 'founder'])
def test_selection_and_adaptation_changes_cannot_masquerade_as_matched_extension(tmp_path, fault):
    settings, matrices = fixture(tmp_path)
    native = Path(settings['native_method_matrix'])
    stage = native / matrices[native]['stages'][0]['path']
    if fault == 'subset': settings['seeds'] = [1, 2]
    elif fault == 'duplicate': settings['seeds'] = [1, 1, 3, 4]
    elif fault == 'method': settings['methods'] = ['gepa']
    elif fault == 'founder':
        (stage / 'plan.json').unlink()
        save_record(stage / 'plan.json', {'initial_policy_sha256': 'different-founder'})
    else:
        config = extension.read(stage / 'config.json')
        if fault == 'tasks': config['training']['tasks'] = ['new-task']
        elif fault == 'horizon': config['slots'] = 8
        else: config['meta_ablation'] = {'disabled': True}
        write(stage / 'config.json', config)
    with pytest.raises(ValueError):
        extension.resolve(settings, mode='http', verify_matrix=lambda p: matrices[p])


def test_frozen_reference_and_runtime_identity_are_rechecked(tmp_path):
    settings, matrices = fixture(tmp_path)
    jobs, _, evidence = extension.resolve(settings, mode='http', verify_matrix=lambda p: matrices[p])
    destination = tmp_path / 'extension'
    rows = []
    for job in jobs:
        path = 'stages/' + job['id']
        write(destination / path / 'config.json', job['config'])
        save_record(destination / path / 'plan.json', {'initial_policy_sha256': 'common-founder',
            'implementation': 'r1-implementation',
            'execution': {'allocated_calls': 100, 'allocated_tokens': 1000}})
        rows.append({'id': job['id'], 'path': path})
    matrix = {'extension': evidence, 'stages': rows}
    extension.verify_binding(destination, matrix)
    changed = destination / rows[0]['path'] / 'config.json'
    config = extension.read(changed); config['models']['actor'] = 'different-model'; write(changed, config)
    with pytest.raises(ValueError, match='matched R1 contract'):
        extension.verify_binding(destination, matrix)
    write(changed, jobs[0]['config'])
    ref = Path(evidence['pairs'][0]['gepa_stage']) / 'config.json'
    ref.write_text(ref.read_text() + '\n')
    with pytest.raises(ValueError, match='comparison reference changed'):
        extension.verify_binding(destination, matrix)


@pytest.mark.parametrize('action', ['run', 'resume'])
def test_direct_stage_entry_loads_runtime_before_resolution_without_dispatch(tmp_path, action):
    runtime = tmp_path / 'runtime.sh'
    runtime.write_text('export RSI_EXTENSION_RUNTIME_MARKER=loaded\n')
    python = tmp_path / 'python-stop'
    python.write_text('#!/bin/sh\nprintf "%s\\n" "$RSI_EXTENSION_RUNTIME_MARKER" >&2\nexit 23\n')
    python.chmod(0o755)
    result = subprocess.run(['bash', str(SCRIPTS / 'run_r1_method_extension.sh'),
                             action, str(tmp_path / 'unstarted'), 'exact-stage'],
        env={**os.environ, 'RSI_PYTHON': str(python), 'RSI_RUNTIME_ENV': str(runtime)},
        capture_output=True, text=True)
    assert result.returncode == 23 and result.stderr.strip() == 'loaded'
    assert not (tmp_path / 'unstarted').exists()
