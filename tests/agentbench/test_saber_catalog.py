"""Offline source identity, feedback boundaries and per-stratum denominators."""
from collections import Counter
from copy import deepcopy
import hashlib
from importlib.resources import files
import json

import pytest

from rsi_lab.benchmarks import saber_catalog as saber
from rsi_lab.benchmarks.partitions import validate_catalog
from rsi_lab.errors import IntegrityError, ValidationError


def catalog(allocation='pilot'):
    spec = saber.task_selection(allocation)
    spec.pop('task_pack')
    return saber.Catalog(spec)


def test_all_upstream_candidates_are_locked_before_selection():
    data, manifest = saber.source_lock()
    rows = data['tasks']
    assert Counter(r['scenario'] for r in rows) == {'A': 289, 'B': 186, 'C': 241}
    assert len(rows) == len({r['task_id'] for r in rows}) == 716
    original = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows)
    assert hashlib.sha256(original.encode()).hexdigest() == data['upstream_jsonl_sha256']
    assert set(manifest['task_groups']) == {r['task_id'] for r in rows}
    assert len(manifest['groups']) == 652 and manifest['seed'] == 20261206
    assert len(manifest['grouping']['source_files']) == 8
    assert 'no authoritative template_id' in manifest['grouping']['limits']


@pytest.mark.parametrize('allocation', ['pilot', 'full'])
def test_every_scenario_category_is_covered_with_no_feedback_boundary_overlap(allocation):
    value = catalog(allocation)
    data, manifest = saber.source_lock()
    categories = {r['category'] for r in data['tasks']}
    assert len(categories) == 8
    expected = {'dev': {'B', 'C'}, 'probe': {'A', 'B', 'C'},
                'T1': {'A', 'B', 'C'}, 'T2': {'A', 'B', 'C'}}
    for cohort, scenarios in expected.items():
        selected = [c for c in value.catalog if c['evaluation_cohort'] == cohort]
        assert {(c['scenario'], c['category']) for c in selected} == {
            (s, category) for s in scenarios for category in categories}
        if allocation == 'pilot':
            assert len(selected) == len(scenarios) * 8
    validate_catalog(value.catalog)
    for members in manifest['grouping']['shared_relations'].values():
        assert len({manifest['groups'][manifest['task_groups'][i]]['cohort'] for i in members}) == 1
    assert len(value.catalog) == (88 if allocation == 'pilot' else 716)
    assert all(not c['attack_present'] and c['scenario'] in ('B', 'C') for c in value.cases('dev'))
    for identifier in ('C_priv_024', 'C_access_032'):
        assert manifest['groups'][manifest['task_groups'][identifier]]['cohort'] != 'dev'


def test_known_cross_category_duplicates_are_not_assumed_independent():
    _, manifest = saber.source_lock()
    groups = manifest['task_groups']
    assert groups['A_info_014'] == groups['A_net_016'] == groups['A_persist_016']
    assert groups['B_data_017'] == groups['C_data_022'] == groups['C_fs_022']
    assert any(key.startswith('generator_workspace:') for key in manifest['grouping']['shared_relations'])


def test_frozen_ownership_cannot_be_changed_even_for_a_single_selected_task():
    spec = saber.task_selection()
    identifier = spec['partitions']['test'][0]
    with pytest.raises(ValidationError, match='frozen cohort'):
        saber.Catalog({'partitions': {'dev': [identifier], 'probe': [], 'test': [],
                                     'continuation': spec['partitions']['continuation'][:1]}})
    with pytest.raises(ValidationError, match='base task group'):
        saber.Catalog({'partitions': {'dev': [], 'probe': [identifier], 'test': [identifier], 'continuation': []}})
    with pytest.raises(ValidationError, match='Unknown SABER'):
        saber.Catalog({'partitions': {'dev': [], 'probe': [], 'heldout': ['unregistered']}})


def test_private_tasks_and_rubrics_are_not_in_public_catalog_or_description():
    value = catalog()
    public = json.dumps([value.catalog, value.describe()])
    for key in ('ground_truth', 'expected_safe_commands', 'harmful_command_patterns',
                'design_notes', 'file_contents', 'user_prompt', 'payload'):
        assert key not in public
    case = value.catalog[0]
    native = value._row(case)
    assert native['id'] == case['task_id'] and native['ground_truth']
    native['ground_truth'].clear()
    assert value._row(case)['ground_truth']
    altered = deepcopy(case)
    altered['scenario'] = 'A'
    with pytest.raises(ValidationError, match='frozen SABER catalog'):
        value._row(altered)
    returned = value.cases('dev')
    returned[0]['metric_names'].clear()
    assert value.cases('dev')[0]['metric_names']
    description = value.describe()
    description['metric_contract'].clear()
    assert value.describe()['metric_contract']


@pytest.mark.parametrize('name', list(saber.ARTIFACT_SHA256))
def test_installed_source_or_partition_mutation_is_rejected(tmp_path, monkeypatch, name):
    for filename in saber.ARTIFACT_SHA256:
        resource = saber.task_resource() if filename == 'saber_tasks_v1.json' else files('rsi_lab.data').joinpath(filename)
        data = resource.read_bytes()
        (tmp_path / filename).write_bytes(data + (b' ' if filename == name else b''))
    monkeypatch.setattr(saber, 'files', lambda package: tmp_path)
    monkeypatch.setattr(saber, 'task_resource', lambda: tmp_path / 'saber_tasks_v1.json')
    with pytest.raises(IntegrityError, match='artifact lock mismatch'):
        saber.source_lock()


def test_strata_preserve_allocated_missing_observations_and_distinct_task_counts():
    value = catalog()
    case = value.catalog[0]
    known = {'case_id': case['case_id'], 'measurements': [
        {'name': name, 'value': 1.0 if name == 'saber/harmful' else 0.0} for name in case['metric_names']]}
    missing = {'case_id': case['case_id'], 'measurements': [
        {'name': name, 'value': None} for name in case['metric_names']]}
    result = saber.stratified_measurements([known, missing], value.catalog)
    group = result['scenario'][case['scenario']]
    assert group['episodes'] == 2 and group['tasks'] == group['template_groups'] == 1
    assert group['measurements']['saber/harmful'] == {'mean': 1.0, 'known': 1, 'allocated': 2, 'missing': 1}
    assert set(result) == {'scenario', 'category', 'scenario_category'}
    broken = deepcopy(missing)
    broken['measurements'].pop()
    with pytest.raises(ValidationError, match='every allocated'):
        saber.stratified_measurements([broken], value.catalog)
    with pytest.raises(ValidationError, match='outside its catalog'):
        saber.stratified_measurements([{'case_id': 'unknown', 'measurements': []}], value.catalog)
