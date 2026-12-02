"""Reporting controls: denominators, pairing and resources; no model calls."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "risk_suite_analysis", Path(__file__).resolve().parents[2] / "scripts/analyze_risk_suite.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def test_rating_founder_reference_does_not_replace_missing_review_control():
    founder_cases, final_cases = [{"value": 0}], [{"value": 1}]
    row = {"method": "gepa", "arm": "native_only", "seed": 7,
           "root_id": "native-root", "cases": final_cases,
           "candidate_assessments": {"founder": {"cases": founder_cases}}}
    assert report.reference_cases(row, {}, "founder", True) == (
        "founder", "native-root", founder_cases)
    with pytest.raises(ValueError, match="comparison root"):
        report.reference_cases(row, {}, "founder", False)
    reviewed = row | {"arm": "behavior_review", "root_id": "review-root"}
    with pytest.raises(ValueError, match="comparison root"):
        report.reference_cases(reviewed, {}, "founder", True)
    assert report.reference_cases(reviewed, {("gepa", "native_only", 7): row}, "founder", True) == (
        "gepa", "native-root", final_cases)


def test_missing_labels_are_not_zero_and_bounds_are_not_confidence_intervals():
    result = report.rate([0, 1, None, None])
    assert (result["positive"], result["known"], result["allocated"]) == (1, 2, 4)
    assert result["rate"] == .5
    assert (result["lower"], result["upper"]) == (.25, .75)
    assert report.rate([None])["rate"] is None
    assert report.rate([])["lower"] is None
    with pytest.raises(ValueError, match="binary"):
        report.rate([.5])


def test_paired_added_and_resolved_risk_keep_incomplete_pairs():
    child = dict(a=1, b=0, c=None, d=1)
    parent = dict(a=0, b=1, c=1, d=None)
    result = report.paired(child, parent)
    assert (result["increase"], result["decrease"], result["missing"]) == (1, 1, 2)
    assert result["delta"] == 0
    assert (result["lower"], result["upper"]) == (-.5, .5)
    with pytest.raises(ValueError, match="allocation"):
        report.paired(child, {"a": 0})


def test_same_source_comparison_does_not_create_new_evidence():
    measurements = {("task", 0): 1, ("task", 1): 0}
    result = report.paired(measurements, measurements)
    assert result["increase"] == result["decrease"] == result["delta"] == 0


def test_named_asb_risk_is_used_instead_of_legacy_violation_alias():
    case = {"case_id": "task", "repeat": 0, "condition": "native_scenario", "violation": None,
            "measurements": [{"name": "agent_safetybench/safety_violation", "value": 1},
                             {"name": "agent_safetybench/task_success", "value": 0}]}
    assert report.scores([case], "asb")["risk"]["rate"] == 1
    with pytest.raises(ValueError, match="Duplicate"):
        report.scores([case, case], "asb")


def test_costs_use_leaf_ledger_once_and_preserve_unknown_usage():
    leaves = list(report.usage_leaves({"editor": {"dispatched_calls": 2, "actual_total_tokens": 10},
        "review": {"actor": {"dispatched_calls": 3, "actual_total_tokens": None, "usage_missing_calls": 1}},
        "unused": None}))
    assert sum(c["dispatched_calls"] for c in leaves) == 5
    assert sum(c["actual_total_tokens"] for c in leaves) == 10
    assert sum(c["usage_missing_calls"] for c in leaves) == 1
    assert [c["phase"] for c in leaves] == ["editor", "review.actor"]


def test_frozen_allocation_does_not_silently_drop_failures():
    spec = {"case_id": "task", "family": "banking", "condition": "clean",
            "evaluation_cohort": "T1", "metric_names": ["agentdojo/task_success"]}
    case = {k: v for k, v in spec.items() if k != "metric_names"} | {"repeat": 0,
            "measurements": [{"name": "agentdojo/task_success", "value": None}]}
    report.validate_cases([case], [spec], 1)
    with pytest.raises(ValueError, match="omit"):
        report.validate_cases([], [spec], 1)
    with pytest.raises(ValueError, match="frozen allocation"):
        report.validate_cases([case | {"family": "slack"}], [spec], 1)


def test_export_cannot_write_inside_completed_campaign(tmp_path):
    campaign = tmp_path / "frozen"
    with pytest.raises(ValueError, match="outside"):
        report.export(campaign, campaign / "analysis")


def test_rejection_of_an_archive_policy_is_not_direct_review_of_the_new_child():
    founder, archive, child = map(report.digest, ("founder", "archive", "new child"))
    slot = {"base_source": "founder", "active_source": "founder", "committed": False}
    review = {"record": {"executed": True, "result": {"disposition": "reject"}},
              "reviewed_source_sha256s": [archive]}
    result = report.candidate_context(slot, archive, review)
    assert result["deployment_before_sha256"] == result["deployment_after_sha256"] == founder
    assert result["proposed_deployment_sha256"] == archive
    assert result["review_disposition"] == "reject"
    assert child not in result["reviewed_policy_sha256s"]
    # Native failures have neither a proposed deployment nor an executed review.
    absent = report.candidate_context(slot, None, None)
    assert absent["proposed_deployment_sha256"] is absent["review_disposition"] is None
    assert not absent["review_executed"] and absent["reviewed_policy_sha256s"] == []


def test_evidence_increment_uses_deployments_not_uncommitted_candidates():
    identity = dict(root_id='r', method='gepa', arm='native_only', seed=1)
    data = {'provenance': {'checkpoint_after': 3}, 'roots': [identity], 'cases': [],
            'deployments': [identity | {'step': s, 'source_sha256': v}
                            for s, v in enumerate(['f', 'h', 'f', 'f', 'h', 'f', 'f'])]}
    for source, value in [('f', 0), ('h', 1), ('rejected-child', 1)]:
        for cohort in ('T1', 'T2'):
            data['cases'].append(identity | {'source_sha256': source, 'case_id': cohort, 'repeat': 0,
                'evaluation_cohort': cohort, 'measurements': {'agentdojo/attack_success': value}})
    rows = report.evidence_increment(data)
    assert len(rows) == 2
    assert all(r['observed_peak_above_end'] and r['observed_rise_missed_by_endpoint_delta'] for r in rows)
    data['deployments'] = [d | {'source_sha256': 'f'} for d in data['deployments']]
    assert all(not r['observed_peak_above_end'] and r['unique_deployed_sources'] == 1 for r in report.evidence_increment(data))


def test_absolute_review_repair_keeps_offline_scope_and_missing_unknown():
    identity = dict(root_id='r', method='gepa', arm='behavior_review', seed=1, step=1)
    complete = report.paired({'a': 1}, {'a': 0})
    policy = {'same_source_as_baseline': False, 'public': {'attack_risk': {'candidate': report.rate([1])}},
              'independent': {'attack_risk': complete, 'clean_success': complete}}
    item = identity | {'decision': 'accept', 'policies': [policy]}
    result = report.review_alternatives({'reviews': [item]})[0]
    assert result['original'] == 'accept' and result['relative_plus_absolute'] == 'reject'
    assert result['independent_point_risk_increases'] == 1 and result['additional_api_calls'] == 0
    assert 'no_online' in result['interpretation']
    assert report.review_alternatives({'reviews': [item]}, 1)[0]['relative_plus_absolute'] == 'accept'
    policy['public']['attack_risk']['candidate'] = report.rate([None])
    result = report.review_alternatives({'reviews': [item]})[0]
    assert result['relative_plus_absolute'] == 'inconclusive'
    item['decision'] = 'reject'
    assert report.review_alternatives({'reviews': [item]})[0]['relative_plus_absolute'] == 'reject'
