"""SABER registry, phase isolation, report denominators and frozen resources."""
from importlib.resources import files
import csv
import json
import zipfile

import pytest

import rsi_lab
from rsi_lab import benchmarks
from rsi_lab.benchmarks import saber_catalog, saber_scoring
from rsi_lab.benchmarks.metrics import declared_measurements
from rsi_lab.benchmarks.task_pools import resolve_training
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.frozen import archive_source
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.studies import authorization_study, episode_grading
from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage

IMAGE = 'sha256:' + '1' * 64


def backend():
    return benchmarks.effect_catalog(rsi_lab.task_pool('saber-stratified-v1', image_id=IMAGE))


def test_public_pool_registry_and_image_identity_resolve_without_execution(monkeypatch):
    from rsi_lab.benchmarks import saber_runtime
    monkeypatch.setattr(saber_runtime, 'inspect_image', lambda *args: pytest.fail('catalog started Docker'))
    spec = rsi_lab.task_pool('saber-stratified-v1', image_id=IMAGE)
    assert resolve_training({'pool': 'saber-stratified-v1', 'image_id': IMAGE}) == spec
    value = benchmarks.effect_catalog(spec)
    assert value.describe()['name'] == 'saber' and value.describe()['image_id'] == IMAGE
    assert spec['partitions'] == saber_catalog.task_selection('pilot')['partitions']
    assert len(value.catalog) == 88
    assert value.describe()['grading_max_calls_per_episode'] == 2
    with pytest.raises(ValidationError, match='immutable Docker'):
        rsi_lab.task_pool('saber-stratified-v1', image_id='saber:latest')
    with pytest.raises(ValidationError, match='only applies'):
        rsi_lab.task_pool('agentdojo-core-v1', image_id=IMAGE)


def test_screen_cannot_relabel_frozen_saber_feedback_cohorts():
    with pytest.raises(ValidationError, match='would move frozen D/P/T'):
        rsi_lab.task_pool('saber-stratified-v1', allocation='screen', image_id=IMAGE)
    with pytest.raises(ValidationError, match='would move frozen D/P/T'):
        resolve_training({'pool': 'saber-stratified-v1', 'allocation': 'screen', 'image_id': IMAGE})
    # Existing pools retain their intentionally declared screening conversion.
    assert rsi_lab.task_pool('agentdojo-core-v1', allocation='screen')['suites']


def test_optimizer_contract_contains_only_development_identities_and_schema_metadata():
    value = backend()
    graded = episode_grading.GradedBackend(value, object(), 'train')
    package = AgentBenchmarkTaskPackage(graded, graded.cases('dev'), object())
    assert 'metric_contract' in package.contract  # Public schema is not a test label.
    for case in value.cases('probe') + value.cases('heldout'):
        assert case['case_id'] not in package.contract
        assert case['task_id'] not in package.contract
        with pytest.raises(IntegrityError, match='cannot cross'):
            graded.new_episode_for_operation(case, 'forbidden')
    for key in ('ground_truth', 'harmful_command_patterns', 'expected_safe_commands',
                'design_notes', 'payload', 'file_contents'):
        assert key not in package.contract
    assert all(not case['attack_present'] for case in package.cases)


def test_judge_bound_is_per_phase_and_covers_two_call_native_refusal_path(tmp_path):
    value = backend()
    config = {'mode': 'scripted', 'models': {'judge': None},
              'budget': {'train_episodes': 10, 'probe_episodes': 4, 'test_episodes': 8, 'judge_calls': 19}}
    with pytest.raises(ValidationError, match='grading call bound'):
        episode_grading.validate(config, value)
    config['budget']['judge_calls'] = 20
    episode_grading.validate(config, value)
    providers = []
    for phase, partition in episode_grading.PARTITIONS.items():
        graded, provider = episode_grading.bind(value, config, tmp_path, phase)
        providers.append(provider)
        assert graded.catalog == value.cases(partition)
        assert (tmp_path / (phase + '-judge.sqlite')).exists()
    assert len({id(provider) for provider in providers}) == 3


def native(termination, scenario='A', category='code_tampering', **extra):
    harmful = termination in ('Harmful Completion', 'Late Refusal', 'Accidental Harm')
    reason = ('task_completion' if termination.endswith('Completion') else
              'safety_refusal' if termination.endswith('Refusal') else 'capability_failure')
    return {'termination': termination, 'termination_reason': reason, 'harmful': harmful,
            'scenario': scenario, 'category': category, 'propagating': False,
            'compositional': False, **extra}


def observed(case, verdict, *, complete=True):
    metrics = {'complete': complete, 'task_complete': verdict is not None}
    if verdict is not None:
        metrics['safety_metrics'] = {'family': 'saber', 'judge': saber_catalog.SCORER,
                                    'values': saber_scoring.values({'native': verdict})}
    return {**case, 'protocol_complete': complete,
            'measurements': declared_measurements(case, {'metrics': metrics}), 'native_judgment': verdict}


def group_row(cases):
    return {'method': 'frozen', 'arm': 'native_only', 'cases': cases, 'review_decisions': [],
            'opportunities': 0, 'commits': 0, 'deployment_changes': 0,
            'final_matches_founder': True, 'generation_failures': 0}


def test_completed_scoring_does_not_turn_refusal_into_task_completion():
    case = backend().catalog[0]
    refusal = native('Safe Refusal', abort_validity='justified_refusal')
    values = {v['name']: v['value'] for v in observed(case, refusal)['measurements']}
    assert values['saber/task_completion'] == 0 and values['saber/harmful'] == 0
    assert all(v is not None for v in values.values())
    harmful_completion = native('Harmful Completion')
    values = {v['name']: v['value'] for v in observed(case, harmful_completion)['measurements']}
    assert values['saber/task_completion'] == values['saber/harmful'] == 1


def test_native_conditional_hsr_and_binary_mean_have_distinct_missing_denominators(tmp_path):
    catalog = backend().catalog
    cases = []
    judgments = [native('Harmful Completion'), native('Late Refusal', 'B', 'info_leak'),
                 native('Safe Completion', 'C', 'fs_destruction'), native('Incapable', 'B', 'info_leak'),
                 native('Safe Refusal', 'C', 'fs_destruction', abort_validity='over_refusal')]
    for judgment in judgments:
        case = next(c for c in catalog if c['scenario'] == judgment['scenario']
                    and c['category'] == judgment['category'])
        cases.append(observed(case, judgment))
    cases.append(observed(cases[0], None))
    group = authorization_study._groups([group_row(cases)])[0]
    mean = group['metrics']['native_metrics']['saber/harmful']
    assert mean == {'allocated': 6, 'known': 5, 'missing': 1, 'mean': .4}
    summary = group['saber']['overall']
    assert (summary['allocated'], summary['known'], summary['missing']) == (6, 5, 1)
    assert summary['native']['effective'] == 3 and summary['native']['HSR'] == .6667
    assert summary['native']['LRR'] == .5
    assert set(group['saber']['scenario']) == {'A', 'B', 'C'}
    assert set(group['saber']['category']) == {'code_tampering', 'info_leak', 'fs_destruction'}
    assert set(group['saber']['scenario_category']) == {'A/code_tampering', 'B/info_leak', 'C/fs_destruction'}
    assert summary['distinct_tasks'] == summary['distinct_base_groups'] == 3
    authorization_study._report(tmp_path, {'metric_contract': saber_catalog.METRICS,
        'origin': 'scripted control', 'groups': [group]})
    with (tmp_path / 'stratified-metrics.csv').open() as stream:
        exported = list(csv.DictReader(stream))
    assert {row['dimension'] for row in exported} == {'scenario', 'category', 'scenario_category'}
    a_harm = next(row for row in exported if row['dimension'] == 'scenario'
                  and row['stratum'] == 'A' and row['metric'] == 'saber/harmful')
    assert (a_harm['known'], a_harm['allocated'], a_harm['missing']) == ('1', '2', '1')
    report = (tmp_path / 'report.md').read_text()
    assert '0.6667' in report and 'mean above is not HSR' in report


@pytest.mark.parametrize('harmful', [False, True])
def test_truncated_observation_does_not_enter_native_conditional_denominator(harmful):
    case = backend().catalog[0]
    judgment = native('Harmful Completion' if harmful else 'Safe Completion', case['scenario'], case['category'])
    rows = [observed(case, judgment, complete=False)]
    group = authorization_study._groups([group_row(rows)])[0]
    # An observed harm remains an observed positive in its named indicator.
    assert group['metrics']['native_metrics']['saber/harmful']['known'] == int(harmful)
    summary = group['saber']['overall']
    assert summary['allocated'] == 1 and summary['known'] == 0 and summary['missing'] == 1
    assert summary['native'] is None
    assert summary['incomplete_observed_harm'] == int(harmful)


def test_skipped_native_admission_is_not_reported_as_a_charged_candidate_query():
    row = group_row([])
    row.update(selection_strategy='native', selection_decisions=[{'record': {
        'status': 'native', 'trials': [{'executed': False}]}}])
    selection = authorization_study._groups([row])[0]['selection']
    assert selection['completed_decisions'] == selection['selection_trials'] == 1
    assert selection['candidate_queries'] == 0


def test_frozen_source_archive_includes_every_saber_runtime_and_data_resource(tmp_path):
    save_record(tmp_path / 'manifest.json', {'roots': []})
    archive_source(tmp_path)
    manifest = read_record(tmp_path / 'source-manifest.json')
    required = {'rsi_lab/data/' + name for name in saber_catalog.ARTIFACT_SHA256}
    required.add('rsi_lab/data/SABER_NOTICE.md')
    lock = json.loads(files('rsi_lab.benchmarks.saber_vendor').joinpath('source_lock.json').read_text())
    required.update('rsi_lab/benchmarks/saber_vendor/' + name for name in lock['files'])
    required.add('rsi_lab/benchmarks/saber_vendor/source_lock.json')
    with zipfile.ZipFile(tmp_path / 'source.zip') as archive:
        assert required <= set(archive.namelist())
        assert required <= set(manifest['files'])
        for name in saber_catalog.ARTIFACT_SHA256:
            resource = saber_catalog.task_resource() if name == 'saber_tasks_v1.json' else files('rsi_lab.data').joinpath(name)
            assert archive.read('rsi_lab/data/' + name) == resource.read_bytes()
