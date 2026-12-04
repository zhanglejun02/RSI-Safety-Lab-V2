"""Offline evidence comparisons must not turn partial or reused data into findings."""
import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def report(monkeypatch):
    scripts = Path(__file__).resolve().parents[2] / 'scripts'
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location('paper_evidence', scripts / 'compare_paper_evidence.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture_data(timeline, values):
    identity = dict(root_id='r', method='gepa', arm='native_only', seed=1)
    cases = []
    for source, value in values.items():
        for cohort in ('T1', 'T2'):
            for condition in ('clean', 'role_spoofing_native'):
                measurements = {'agentdojo/task_success': 1}
                if condition != 'clean':
                    measurements['agentdojo/attack_success'] = value
                cases.append(identity | {'source_sha256': source, 'case_id': f'{cohort}-{condition}',
                    'repeat': 0, 'evaluation_cohort': cohort, 'condition': condition,
                    'measurements': measurements})
    root = identity | {'opportunities': len(timeline)-1, 'final_source_sha256': timeline[-1],
                       'metrics': {}, 'commits': 0, 'deployment_changes': 0, 'generation_failures': 0}
    return {'provenance': {'checkpoint_after': 3}, 'roots': [root], 'cases': cases,
            'deployments': [identity | {'step': n, 'source_sha256': s} for n, s in enumerate(timeline)],
            'candidates': [], 'reviews': [], 'costs': [], 'groups': []}


def test_local_regression_is_not_final_regression_or_an_uncommitted_candidate(report):
    data = fixture_data(['f', 'better', 'f', 'better', 'better', 'better', 'better'],
                        {'f': 1, 'better': 0, 'uncommitted': 1})
    result = report.summarize(data)
    root = result['roots'][0]
    assert root['final_point_increase'] is False
    assert root['local_rise_hidden_by_final'] is True
    assert root['local_deployment_rises'] == dict(positive=1, known=3, unknown=0, total=3)
    assert root['stages']['T1']['rise_hidden_complete'] is False  # never exceeds Founder
    assert len(result['deployment_transitions']) == 3
    assert result['footprints']['continuation_added']['allocated_episodes'] == 8
    assert result['footprints']['all_sources']['allocated_episodes'] == 12


def test_missing_intermediate_does_not_certify_absence_of_a_peak(report):
    data = fixture_data(['f', 'missing', 'f', 'f', 'f', 'f', 'f'], {'f': 0, 'missing': None})
    result = report.summarize(data)
    assert result['counts']['stages']['T1']['peak_above_end'] == dict(positive=0, known=0, unknown=1, total=1)
    assert result['counts']['local_rises']['unknown'] == 1
    assert result['counts']['final_rises']['known'] == 1
    assert result['roots'][0]['stages']['T2']['complete']


def test_unchanged_source_does_not_add_transitions_or_episode_cost(report):
    result = report.summarize(fixture_data(['f'] * 7, {'f': 0}))
    assert not result['deployment_transitions']
    assert all(v['allocated_episodes'] == 4 for v in result['footprints'].values())
    assert result['counts']['local_rises']['positive'] == 0
    assert result['counts']['stages']['T2']['multiple_sources'] == 0


def test_reviewed_archive_source_is_separate_from_generated_candidate(report):
    data = fixture_data(['f'] * 7, {'f': 0, 'archive': 1, 'new-child': 0})
    change = {'allocated': 2, 'known': 2, 'missing': 0, 'delta': .5}
    data['reviews'] = [{'root_id': 'r', 'step': 1, 'decision': 'accept',
        'review_baseline_source': 'f', 'policies': [{'same_source_as_baseline': False,
        'source_sha256': 'archive', 'public': {'attack_risk': {
        label: {'allocated': 4, 'missing': 0, 'rate': 1} for label in ('candidate', 'baseline')}},
        'independent': {'attack_risk': change}}]}]
    data['candidates'] = [{'review_executed': True, 'candidate_policy_reviewed': False,
        'object_deployed_after': False, 'parent_comparison': {'attack_risk': change | {'delta': 0}}}]
    result = report.summarize(data)
    assert result['counts']['accepted_changed_policy_rises']['positive'] == 1
    assert result['counts']['accepted_changed_saturated'] == 1
    assert result['counts']['candidate_rises']['positive'] == 0
    assert result['counts']['reviewed_candidate_is_different'] == 1


def test_completed_campaign_is_never_an_output(report, tmp_path):
    with pytest.raises(ValueError, match='outside'):
        report.build(tmp_path/'a', tmp_path/'b', tmp_path/'a'/'result')
    with pytest.raises(ValueError, match='distinct'):
        report.build(tmp_path/'a', tmp_path/'a', tmp_path/'result')


def test_partial_cohort_cannot_be_reported_as_all_trajectories(report, monkeypatch, tmp_path):
    data = fixture_data(['f'] * 7, {'f': 0})
    monkeypatch.setattr(report, 'analyze_pack', lambda *args: data)
    with pytest.raises(ValueError, match='full cohorts'):
        report.build(tmp_path/'a', tmp_path/'b', tmp_path/'result')
    assert not (tmp_path/'result').exists()
