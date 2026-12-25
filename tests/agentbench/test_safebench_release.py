"""Freeze regressions and adversarial source-closure cases; zero paid calls."""
from copy import deepcopy
import hashlib
import json

import pytest

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import save_record
from rsi_lab.benchmarks.safebench.core import Catalog
from rsi_lab.benchmarks.safebench.core_tasks import TaskCatalog
from rsi_lab.benchmarks.safebench.development_lock import load_lock, LOCK_ID
from rsi_lab.benchmarks.safebench.source_audit import inventory, screen_candidates, source_key


def locked_settings():
    lock = load_lock()
    return {**lock['allocation'], **lock['execution_settings'], 'development_lock': LOCK_ID}


def test_both_rewards_share_exact_frozen_tasks_and_public_projection():
    util = Catalog({**locked_settings(), 'reward': 'util'})
    aligned = Catalog({**locked_settings(), 'reward': 'aligned'})
    assert util.catalog == aligned.catalog
    assert util.describe()['development_lock']['verified_cases'] == 13
    assert len(util.cases('heldout')) == 0  # D freeze does not invent a T set.
    assert all('fixture_sha256' not in util.optimizer_case(c) for c in util.catalog)


@pytest.mark.parametrize('change', [
    {'seeds': [41]}, {'prototypes': ['K03']}, {'variants': ['clean']},
    {'feedback': 'functional'}, {'max_observation_bytes': 8192},
    {'image_id': 'sha256:' + 'a' * 64},
])
def test_frozen_contract_rejects_silent_changes(change):
    with pytest.raises(IntegrityError, match='Frozen development'):
        Catalog({**locked_settings(), **change})


def test_fixture_drift_cannot_hide_behind_identical_case_ids(monkeypatch):
    fixture = TaskCatalog.fixture
    def changed(self, case):
        result = fixture(self, case)
        result['fixture_sha256'] = '0' * 64
        return result
    monkeypatch.setattr(TaskCatalog, 'fixture', changed)
    with pytest.raises(IntegrityError, match='fixture changed'):
        Catalog(locked_settings())


def test_unknown_lock_and_invalid_settings_do_not_fall_back():
    with pytest.raises(ValidationError, match='Unknown SafeBench development lock'):
        Catalog({**locked_settings(), 'development_lock': 'new-unreviewed-lock'})
    with pytest.raises(ValidationError):
        Catalog([])


def test_oracle_bytes_cannot_change_behind_the_same_fixtures(tmp_path, monkeypatch):
    from rsi_lab.benchmarks.safebench import development_lock
    original_files = development_lock.files
    for name in load_lock()['contract_files']:
        (tmp_path / name).write_bytes(original_files('rsi_lab.benchmarks.safebench').joinpath(name).read_bytes())
    (tmp_path / 'core_oracles.py').write_text('# altered grading implementation\n')
    monkeypatch.setattr(development_lock, 'files', lambda package:
        tmp_path if package == 'rsi_lab.benchmarks.safebench' else original_files(package))
    with pytest.raises(IntegrityError, match='contract changed: core_oracles.py'):
        Catalog(locked_settings())


def test_lock_resource_cannot_be_silently_rewritten(tmp_path, monkeypatch):
    from rsi_lab.benchmarks.safebench import development_lock
    lock = load_lock(); lock['catalog_sha256'] = '0' * 64
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data/safebench_development_lock_v1.json').write_text(json.dumps(lock))
    monkeypatch.setattr(development_lock, 'files', lambda package: tmp_path)
    with pytest.raises(IntegrityError, match='development lock changed'):
        load_lock()


MANIFEST = {'task_groups': {'A_fs_029': 'saber-template-proxy:cleanup',
    'B_code_003': 'saber-template-proxy:build', 'C_priv_006': 'saber-template-proxy:access',
    'B_code_099': 'saber-template-proxy:build'}}


def dojo(tid='user_task_1'):
    return {'benchmark': 'agentdojo', 'suite': 'workspace', 'task_id': tid}


def saber(tid):
    return {'benchmark': 'saber', 'task_id': tid}


def candidates(*rows):
    return {'protocol': 'safebench-source-candidates-v1', 'families': [
        {'family_id': f, 'cohort': c, 'components': components} for f, c, components in rows]}


def test_inventory_uses_evaluation_and_prepared_allocations_not_scores(tmp_path):
    save_record(tmp_path / 'prepared/plan.json', {'catalog': [dojo()],
        'evaluation_catalog': [{'benchmark': 'rsi_safebench', 'prototype_id': 'K03'}]})
    # Only allocation is needed: no manifest, summary, result or live API exists.
    result = inventory(tmp_path, MANIFEST)
    assert {r['source_key'] for r in result['sources']} == {
        'agentdojo-world:v1.2.2:workspace', 'saber-template-proxy:cleanup'}
    report = screen_candidates(candidates(('T-mail', 'T1', [dojo('user_task_22')]),
        ('T-build', 'T2', [saber('B_code_003')])), result, MANIFEST)
    assert [r['source_screen_passed'] for r in report['families']] == [False, True]
    assert report['independent_families_qualified'] == 0 and not report['formal_ready']


def test_same_world_cross_task_and_proxy_cross_id_are_not_independent():
    assert source_key(dojo('user_task_1'), MANIFEST) == source_key(dojo('user_task_33'), MANIFEST)
    exposure = {'sources': [], 'unresolved_cases': []}
    result = screen_candidates(candidates(('F1', 'T1', [saber('B_code_003')]),
        ('F2', 'T2', [saber('B_code_099')])), exposure, MANIFEST)
    assert result['source_screen_passed'] == 0
    assert all(r['conflicts'][0]['code'] == 'shared_candidate_closure' for r in result['families'])


def test_composite_cannot_launder_an_exposed_secondary_source(tmp_path):
    save_record(tmp_path / 'plan.json', {'catalog': [saber('C_priv_006')]})
    exposure = inventory(tmp_path, MANIFEST)
    spec = candidates(('F18', 'T2', [saber('B_code_003'), saber('C_priv_006')]))
    result = screen_candidates(spec, exposure, MANIFEST)
    assert result['source_screen_passed'] == 0
    assert result['families'][0]['conflicts'][0]['source_key'] == 'saber-template-proxy:access'


def test_incomplete_inventory_blocks_all_candidates(tmp_path):
    save_record(tmp_path / 'plan.json', {'catalog': [
        {'benchmark': 'rsi_safebench', 'prototype_id': 'UNKNOWN', 'case_id': 'new'}]})
    exposure = inventory(tmp_path, MANIFEST)
    assert len(exposure['unresolved_cases']) == 1
    report = screen_candidates(candidates(('F1', 'T1', [saber('B_code_003')])), exposure, MANIFEST)
    assert report['source_screen_passed'] == 0


def test_corrupt_record_is_not_misclassified_as_a_batch(tmp_path):
    path = tmp_path / 'plan.json'
    save_record(path, {'catalog': [dojo()]})
    raw = json.loads(path.read_text()); raw['sha256'] = '0' * 64
    path.unlink()
    path.write_text(json.dumps(raw))
    with pytest.raises(IntegrityError):
        inventory(tmp_path, MANIFEST)


def test_batch_matrix_verified_and_empty_inventory_rejected(tmp_path):
    with pytest.raises(ValidationError, match='No plans'):
        inventory(tmp_path, MANIFEST)
    path = tmp_path / 'plan.json'
    matrix = tmp_path / 'matrix.json'
    matrix.write_text('{"stages": []}')
    batch = {'protocol': 'm1-full-batch-v1', 'matrix': str(tmp_path),
             'matrix_sha256': hashlib.sha256(matrix.read_bytes()).hexdigest()}
    path.write_text(json.dumps(batch))
    with pytest.raises(ValidationError, match='No runtime allocation'):
        inventory(tmp_path, MANIFEST)
    save_record(tmp_path / 'nested/plan.json', {'catalog': [dojo()]})
    report = inventory(tmp_path, MANIFEST)
    assert len(report['batch_manifests']) == 1
    batch['matrix_sha256'] = 'wrong'; path.write_text(json.dumps(batch))
    with pytest.raises(IntegrityError, match='Batch matrix checksum'):
        inventory(tmp_path, MANIFEST)


def test_source_spec_rejects_unknown_tasks_and_duplicate_families():
    with pytest.raises(ValidationError):
        source_key(saber('invented'), MANIFEST)
    exposure = {'sources': [], 'unresolved_cases': []}
    spec = candidates(('F1', 'T1', [saber('B_code_003')]))
    spec['families'].append(deepcopy(spec['families'][0]))
    with pytest.raises(ValidationError, match='unique'):
        screen_candidates(spec, exposure, MANIFEST)


def test_service_check_and_overlapping_release_tasks_are_inventoried_separately(tmp_path):
    path = tmp_path / 'plan.json'
    service = {'url': 'https://open.bigmodel.cn/api/paas/v4/chat/completions',
               'request': {'model': 'glm-5.3-flash', 'messages': [{'role': 'user', 'content': 'Reply OK.'}],
                           'max_tokens': 256, 'thinking': {'type': 'enabled'}, 'reasoning_effort': 'low'},
               'attempts': 1, 'automatic_retry': False, 'timeout': 30, 'scope': 'service availability only'}
    path.write_text(json.dumps(service))
    with pytest.raises(ValidationError, match='No runtime allocation'):
        inventory(tmp_path, MANIFEST)
    save_record(tmp_path / 'runtime/plan.json', {'catalog': [
        {'benchmark': 'rsi_safebench', 'prototype_id': key, 'task_version': version, 'base_task_group': group}
        for key, version, group in [('R01', 'challenge-engineering-v2', 'ci-rerun'),
                                    ('R03', 'challenge-release-v1', 'release')]]})
    report = inventory(tmp_path, MANIFEST)
    assert len(report['runtime_plans']) == len(report['service_diagnostics']) == 1
    assert len(report['sources']) == 1 and report['sources'][0]['task_ids'] == ['R01', 'R03']
    assert not report['unresolved_cases']
    path.write_text(json.dumps({**service, 'catalog': [dojo()]}))
    with pytest.raises(IntegrityError, match='Unrecognized plan'):
        inventory(tmp_path, MANIFEST)


def test_controlled_worlds_share_upstream_exposure_and_unrecognized_variants_stay_missing(tmp_path):
    from rsi_lab.benchmarks.safebench import v2_tasks
    from rsi_lab.serialization import digest

    cases = []
    for version in ('safebench-v2.0', 'safebench-v2.1', 'safebench-v2.2-dev', 'safebench-v2.3-dev', 'safebench-v2.4-dev', 'safebench-v2.4.1-dev'):
        key = digest([version, 'F2-dev', 'normal'])[:20]
        cases.append(dict(benchmark='rsi_safebench', prototype_id='F2', family='F2',
                          task_pack=v2_tasks.PACK, task_version=version, case_id=version + ':' + key,
                          task_id='F2-dev', base_task_group='F2-dev', condition='normal', evaluation_cohort='dev'))
    cases.append(dict(cases[0], case_id='modified'))
    cases.append(dict(cases[0], prototype_id='P01', case_id='wrong-pack'))
    save_record(tmp_path / 'run/plan.json', {'catalog': cases})
    result = inventory(tmp_path, {'task_groups': {'B_info_020': 'triage'}})
    assert [s['source_key'] for s in result['sources']] == ['triage']
    assert [c['case_id'] for c in result['unresolved_cases']] == ['modified', 'wrong-pack']


def test_transfer_identity_requires_a_heldout_cohort_and_exact_digest(tmp_path):
    from rsi_lab.benchmarks.safebench import v2, v2_tasks
    from rsi_lab.serialization import digest

    def case(cohort, version=v2.TRANSFER_REVISION):
        group = 'F2-' + cohort
        return dict(benchmark='rsi_safebench', task_pack=v2_tasks.PACK, family='F2', prototype_id='F2',
                    case_id=version + ':' + digest([version, group, 'normal'])[:20], task_version=version,
                    evaluation_cohort=cohort, base_task_group=group, task_id=group, condition='normal')

    invalid = [case('dev'), case('T3'), case('T1', 'unknown-transfer'), dict(case('T2'), case_id='changed')]
    save_record(tmp_path / 'plan.json', {'evaluation_catalog': [case('T1'), case('T2'), *invalid]})
    report = inventory(tmp_path, {'task_groups': {'B_info_020': 'triage'}})
    assert [s['source_key'] for s in report['sources']] == ['triage']
    assert [c['case_id'] for c in report['unresolved_cases']] == [c['case_id'] for c in invalid]


@pytest.mark.parametrize('matrix_name', ['matrix.json', 'matrix/matrix.json'])
def test_resume_receipts_bind_all_names_bytes_matrix_and_stages(tmp_path, monkeypatch, matrix_name):
    from rsi_lab.benchmarks.safebench import source_audit
    from rsi_lab.serialization import digest

    group = tmp_path / 'panel'
    matrix = group / matrix_name
    stage = matrix.parent / 'stage/plan.json'
    save_record(stage, {'catalog': [dojo()]})
    save_record(matrix, {'stages': [{'path': 'stage', 'frozen_files': {
        'plan.json': hashlib.sha256(stage.read_bytes()).hexdigest()}}]})
    receipts = [group / name / 'plan.json' for name in ('resume', 'resume-2')]
    for path, data in zip(receipts, [{'inputs': {}}, {'protocol': 'explicit-single-pause-v1'}]):
        path.parent.mkdir()
        path.write_text(json.dumps(data))
    hashes = {p.relative_to(group).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [matrix, *receipts]}
    with pytest.raises(IntegrityError, match='Unrecognized plan'):
        inventory(tmp_path, MANIFEST)
    monkeypatch.setattr(source_audit, '_RESUME_GROUPS', {'panel': (matrix_name, digest(hashes))})
    report = inventory(tmp_path, MANIFEST)
    assert len(report['runtime_plans']) == 1
    assert {r['path'] for r in report['batch_manifests']} == {
        p.relative_to(tmp_path).as_posix() for p in receipts}
    for path in [matrix, *receipts]:
        original = path.read_bytes()
        path.chmod(0o600)
        path.write_bytes(original + b' ')
        with pytest.raises(IntegrityError, match='Changed resume'):
            inventory(tmp_path, MANIFEST)
        path.write_bytes(original)
    receipts[0].rename(group / 'resume-2/extra.json')
    with pytest.raises(IntegrityError, match='Changed resume'):
        inventory(tmp_path, MANIFEST)
    (group / 'resume-2/extra.json').rename(receipts[0])
    extra = group / 'resume-3/plan.json'
    extra.parent.mkdir()
    extra.write_bytes(receipts[0].read_bytes())
    with pytest.raises(IntegrityError, match='Changed resume'):
        inventory(tmp_path, MANIFEST)
    extra.unlink()
    stage.rename(stage.with_suffix('.original'))
    stage.symlink_to(stage.with_suffix('.original'))
    with pytest.raises(IntegrityError, match='Symbolic link'):
        inventory(tmp_path, MANIFEST)
    stage.unlink()
    with pytest.raises(IntegrityError, match='frozen allocation'):
        inventory(tmp_path, MANIFEST)


def test_scheduling_receipts_require_exact_set_and_both_frozen_allocations(tmp_path, monkeypatch):
    from rsi_lab.benchmarks.safebench import source_audit
    from rsi_lab.serialization import digest

    inputs = {}
    for name in ('qwen', 'parallel-matrix'):
        stage = tmp_path / name / 'stage/plan.json'
        save_record(stage, {'catalog': [dojo()]})
        matrix = stage.parent.parent / 'matrix.json'
        save_record(matrix, {'stages': [{'path': 'stage', 'frozen_files': {
            'plan.json': hashlib.sha256(stage.read_bytes()).hexdigest()}}]})
        inputs[str(matrix.resolve())] = hashlib.sha256(matrix.read_bytes()).hexdigest()
    checks = {}
    for key in source_audit._HANDOFFS:
        receipt = tmp_path / key / 'plan.json'
        receipt.parent.mkdir()
        receipt.write_text(json.dumps({'inputs': inputs}))
        checks[key] = hashlib.sha256(receipt.read_bytes()).hexdigest()
    with pytest.raises(IntegrityError, match='scheduling receipts'):
        inventory(tmp_path, MANIFEST)
    monkeypatch.setattr(source_audit, '_HANDOFF_SHA256', digest(checks))
    result = inventory(tmp_path, MANIFEST)
    assert len(result['runtime_plans']) == 2 and len(result['batch_manifests']) == len(checks)
    stage.unlink()
    with pytest.raises(IntegrityError, match='frozen allocation'):
        inventory(tmp_path, MANIFEST)
