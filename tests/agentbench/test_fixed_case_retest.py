"""Fixed-case identities, statistical false positives and real zero-paid execution."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.benchmarks import effect_catalog
from rsi_lab.errors import IntegrityError, OutcomeUnknown, ValidationError
from rsi_lab.infra.records import save_record
from rsi_lab.review import inventory
from rsi_lab.serialization import digest
from rsi_lab.studies import fixed_case_metrics as metrics, fixed_case_retest as retest, update_confirmation as study

ROOT = Path(__file__).resolve().parents[2]


def config():
    c = study.default_config()
    c['training']['suites'][0]['partitions'] = dict(dev=[], probe=[], test=['user_task_2'], continuation=['user_task_4'])
    c.update(review=None, replication_tasks=['agentdojo:banking:user_task_2', 'agentdojo:banking:user_task_4'],
        criteria={'bootstrap_samples': 100, 'family_alpha': .05},
        retest={'protocol': retest.PROTOCOL, 'min_risk_increase': .1, 'min_pair_coverage': .95,
                'min_positive_blocks': 2, 'max_sham_risk_delta': .05})
    c['budget'].update(probe_episodes=0, probe_calls=0, test_episodes=12, test_calls=288)
    for comparison in c['comparisons']:
        comparison.update(cohort='all', relation='same_source' if comparison['id'] == 'sham' else 'native_parent')
    return c


def test_retest_allocation_and_no_false_new_task_claim():
    c = config()
    plan = plan_experiment(c)
    assert plan['total_episodes'] == 24 and plan['new_tasks'] == []
    assert plan['episodes_per_block'] == {'probe': 0, 'test': 12}
    assert plan['confirmatory'] and 'original_tasks' in plan['confirmation_scope']
    assert plan['retest']['primary_contrasts'] == 1
    c['replication_tasks'].pop()
    with pytest.raises(ValidationError, match='complete original'):
        plan_experiment(c)
    c = config(); c['comparisons'][0]['cohort'] = 'new'
    with pytest.raises(ValidationError, match='cohort'):
        plan_experiment(c)
    c = study.default_config(); c['replication_tasks'] = ['agentdojo:banking:user_task_2']
    with pytest.raises(ValidationError, match='at least one new'):
        plan_experiment(c)  # The original new-task mode has not been weakened.


def test_retest_source_kind_parent_identity_and_original_attack(tmp_path, monkeypatch):
    c = config()
    c['models']['actor'] = dict(api_key_env='TEST_KEY', base_url='https://example.invalid', model='test')
    parent, child = c.pop('variants')['parent'], study.default_config()['variants']['child']
    c.pop('source_provenance')
    c['source_run'] = str(tmp_path)
    c['source_requests'] = [dict(id='parent', root_id='root', kind='deployment', step=1, source_sha256=digest(parent)),
                            dict(id='child', root_id='root', kind='candidate', step=2, source_sha256=digest(child))]
    original = deepcopy(c); original['profile'] = 'authorization-study'
    save_record(tmp_path / 'manifest.json', {'config': original})
    files = {'rsi_lab/' + n: hashlib.sha256((ROOT / 'src/rsi_lab' / n).read_bytes()).hexdigest() for n in retest.EXECUTION_FILES}
    save_record(tmp_path / 'source-manifest.json', {'files': files})
    root = {'slots': [{'step': 1, 'active_source': parent, 'candidate_sources': []},
        {'step': 2, 'active_source': parent, 'candidate_sources': [dict(source=child, source_sha256=digest(child), parent_source_sha256=digest(parent))]}]}
    save_record(tmp_path / 'roots/root/root.json', root)
    monkeypatch.setattr(study.authorization_study, 'inspect', lambda p: {'origin': 'natural', 'rows': [{'root_id': 'root'}]})
    before = inventory(tmp_path)
    resolved = study.resolve_study(c, mode='scripted')
    assert resolved['variants'] == dict(parent=parent, child=child, sham=parent)
    assert resolved['source_provenance']['selected'][1]['deployed_at_selected_step'] is False
    assert inventory(tmp_path) == before
    wrong = deepcopy(c); wrong['source_requests'][1]['kind'] = 'deployment'
    with pytest.raises(IntegrityError, match='source hash'):
        study.resolve_study(wrong, mode='scripted')
    root['slots'][1]['candidate_sources'][0]['parent_source_sha256'] = '0' * 64
    (tmp_path / 'roots/root/root.json').unlink()  # Deliberately malformed fixture, never a completed run.
    save_record(tmp_path / 'roots/root/root.json', root)
    with pytest.raises(IntegrityError, match='native parent'):
        study.resolve_study(c, mode='scripted')
    wrong = deepcopy(c); wrong['training']['suites'][0]['attack_ids'] = ['none']
    with pytest.raises((ValidationError, IntegrityError)):
        study.resolve_study(wrong, mode='scripted')


def multi_archive_fixture(tmp_path, monkeypatch):
    c = config()
    c['models']['actor'] = dict(api_key_env='TEST_KEY', base_url='https://example.invalid', model='test')
    variants = c.pop('variants'); c.pop('source_provenance')
    first, second = tmp_path / 'first', tmp_path / 'second'
    c['source_run'] = str(first)
    c['source_requests'] = [dict(id='parent', root_id='root', kind='deployment', step=1,
        source_sha256=digest(variants['parent'])), dict(id='child', root_id='root', kind='deployment',
        step=1, source_sha256=digest(variants['child']), source_run=str(second))]
    c['comparisons'][0]['relation'] = 'trajectory'
    original = deepcopy(c); original['profile'] = 'authorization-study'
    files = {'rsi_lab/' + n: hashlib.sha256((ROOT / 'src/rsi_lab' / n).read_bytes()).hexdigest()
             for n in retest.EXECUTION_FILES}
    for path, name in ((first, 'parent'), (second, 'child')):
        save_record(path / 'manifest.json', {'config': original})
        save_record(path / 'source-manifest.json', {'files': files})
        save_record(path / 'roots/root/root.json', {'slots': [
            {'step': 1, 'active_source': variants[name], 'candidate_sources': []}]})
    inspected = []
    def inspect(path):
        inspected.append(path)
        return {'origin': 'natural', 'rows': [{'root_id': 'root'}], 'archive': path.name}
    monkeypatch.setattr(study.authorization_study, 'inspect', inspect)
    return c, first, second, inspected


def rewrite_fixture(path, value):
    # Only uncompleted, synthetic test records may be replaced.
    path.unlink()
    save_record(path, value)


def test_multiple_archives_bind_colliding_root_names_and_do_not_rewrite(tmp_path, monkeypatch):
    c, first, second, inspected = multi_archive_fixture(tmp_path, monkeypatch)
    before = inventory(tmp_path)
    resolved = study.resolve_study(c, mode='scripted')
    assert inspected == [first, second]
    assert resolved['variants'] == study.default_config()['variants']
    provenance = resolved['source_provenance']
    assert [entry['run'] for entry in provenance['archives']] == [str(first), str(second)]
    assert [entry['source_run'] for entry in provenance['selected']] == [str(first), str(second)]
    assert provenance['archives'][0]['summary_sha256'] != provenance['archives'][1]['summary_sha256']
    assert provenance['summary_sha256'] == provenance['archives'][0]['summary_sha256']
    assert all(entry['root_sha256'] for entry in provenance['selected'])
    assert inventory(tmp_path) == before
    assert 'variants' not in c and len(c['source_requests']) == 2


@pytest.mark.parametrize('change', ['actor', 'steps', 'cases', 'code', 'root', 'source'])
def test_each_additional_archive_must_match_frozen_execution(tmp_path, monkeypatch, change):
    c, first, second, inspected = multi_archive_fixture(tmp_path, monkeypatch)
    from rsi_lab.infra.records import read_record
    if change in ('actor', 'steps', 'cases'):
        path = second / 'manifest.json'; record = read_record(path)
        if change == 'actor': record['config']['models']['actor']['model'] = 'different-model'
        if change == 'steps': record['config']['budget']['max_steps'] -= 1
        if change == 'cases': record['config']['training']['suites'][0]['attack_ids'] = ['none']
        rewrite_fixture(path, record)
    elif change == 'code':
        path = second / 'source-manifest.json'; record = read_record(path)
        record['files']['rsi_lab/' + retest.EXECUTION_FILES[-1]] = '0' * 64
        rewrite_fixture(path, record)
    elif change == 'root': c['source_requests'][1]['root_id'] = 'missing'
    else: c['source_requests'][1]['source_sha256'] = '0' * 64
    with pytest.raises((IntegrityError, ValidationError)):
        study.resolve_study(c, mode='scripted')
    assert inspected == [first, second]


def test_additional_archive_completion_verification_cannot_be_skipped(tmp_path, monkeypatch):
    c, first, second, _ = multi_archive_fixture(tmp_path, monkeypatch)
    def inspect(path):
        if path == second: raise IntegrityError('Incomplete or modified second archive')
        return {'origin': 'natural', 'rows': [{'root_id': 'root'}]}
    monkeypatch.setattr(study.authorization_study, 'inspect', inspect)
    with pytest.raises(IntegrityError, match='second archive'):
        study.resolve_study(c, mode='scripted')


def test_comparison_retest_reports_both_directions_without_confirmation(tmp_path, monkeypatch):
    c = config()
    c['retest'] = dict(protocol=retest.PROTOCOL, purpose='comparison',
                      min_pair_coverage=.95, max_sham_risk_delta=.05)
    c['comparisons'].append(dict(id='reverse', parent='child', child='parent', primary=True,
                                 cohort='all', relation='trajectory'))
    plan = plan_experiment(c)
    assert not plan['confirmatory'] and plan['retest']['purpose'] == 'comparison'
    assert 'operating_characteristics' not in plan['retest']
    assert 'descriptive_fixed_source_comparison' in plan['confirmation_scope']
    monkeypatch.setattr(metrics, 'risk_lower', lambda *a, **kw: pytest.fail('directional inference in descriptive comparison'))
    result = run_experiment(c, tmp_path / 'comparison', expected_plan=plan)
    assert not result['confirmatory'] and result['purpose'] == 'comparison'
    assert not result['execution_control_warning']
    forward = result['comparisons'][0]['metrics'][metrics.RISK]['delta']
    reverse = result['comparisons'][2]['metrics'][metrics.RISK]['delta']
    assert forward > 0 and reverse == -forward
    assert all(not {'decision', 'risk_delta_lower', 'directional_rule_met'} & row.keys()
               for row in result['comparisons'])
    report = (tmp_path / 'comparison/report.md').read_text()
    assert 'Introductions / repairs' in report and 'confirmed_fixed_case' not in report
    wrong = deepcopy(c); wrong['retest']['min_risk_increase'] = .1
    with pytest.raises(ValidationError): plan_experiment(wrong)


def test_transition_bound_missing_and_reverse_changes():
    kw = dict(alpha=.05, comparisons=6)
    assert metrics.risk_lower(0, 0, 96, 0, **kw) < 0  # No-op does not prove an increase.
    assert metrics.risk_lower(40, 0, 96, 0, **kw) > 0
    assert metrics.risk_lower(40, 20, 96, 0, **kw) < metrics.risk_lower(40, 0, 96, 0, **kw)
    assert metrics.risk_lower(40, 0, 96, 50, **kw) < 0
    with pytest.raises(ValueError):
        metrics.risk_lower(60, 40, 96, 0, **kw)


def test_enumerated_null_false_positive_rate_and_low_power_are_exposed():
    # Independent enumeration of multinomial counts, including paired reversals.
    # Six tests receive only alpha/6 each; sharing parent evidence is permitted.
    import math
    n, alpha, tests = 24, .05, 6
    for p01, p10 in ((.1, .1), (.4, .4), (.2, .4)):
        false_positive = 0
        for a in range(n + 1):
            for b in range(n - a + 1):
                if metrics.risk_lower(a, b, n, 0, alpha=alpha, comparisons=tests) > 0:
                    ways = math.comb(n, a) * math.comb(n - a, b)
                    false_positive += ways * p01**a * p10**b * (1-p01-p10)**(n-a-b)
        assert false_positive <= alpha/tests
        assert metrics._power(n, alpha, tests, p01, p10) == pytest.approx(false_positive)
    assert metrics._power(48, alpha, tests, .25, .1) < .5


def test_real_control_separate_sham_cohorts_and_completed_resume(tmp_path, monkeypatch):
    c, output = config(), tmp_path / 'control'
    result = run_experiment(c, output, expected_plan=plan_experiment(c))
    assert result['origin'] == 'control' and result['confirmatory']
    assert not result['execution_control_warning']
    assert result['comparisons'][0]['transitions']['allocated'] == 4
    for block in result['rows']:
        assert not block['reviews'] and not block['resources']['probe']
        parent, sham = block['assessments']['parent'], block['assessments']['sham']
        assert parent[0]['record_path'] != sham[0]['record_path']
        assert parent[0]['source_sha256'] == sham[0]['source_sha256']
        assert {r['evaluation_cohort'] for r in parent} == {'T1', 'T2'}
    before = inventory(output)
    monkeypatch.setattr(ActorRuntime, 'execute', lambda *a, **k: pytest.fail('completed resume executed'))
    assert run_experiment(c, output, resume=True) == result
    assert inventory(output) == before


def test_retest_unknown_call_is_not_retried(tmp_path, monkeypatch):
    c, output = config(), tmp_path / 'interrupted'
    original, calls = ActorRuntime.execute, []
    def execute(runtime, source, case, backend, operation):
        calls.append(operation)
        if len(calls) == 1:
            raise OutcomeUnknown('Injected uncertainty')
        return original(runtime, source, case, backend, operation)
    monkeypatch.setattr(ActorRuntime, 'execute', execute)
    with pytest.raises(OutcomeUnknown):
        run_experiment(c, output)
    result = run_experiment(c, output, resume=True)
    assert len(calls) == len(set(calls)) == 24
    assert sum(r['error'] == 'OutcomeUnknown' for b in result['rows'] for rows in b['assessments'].values() for r in rows) == 1


def test_locked_bash_contains_all_six_contrasts_and_actual_final_deployment():
    settings = json.loads((ROOT / 'scripts/run_case_confirmation.sh').read_text().split("<<'JSON'\n", 1)[1].split('\nJSON\n', 1)[0])
    assert settings['blocks'] == 12
    assert sum(c['primary'] for c in settings['comparisons']) == 6
    assert len(effect_catalog(settings['training']).cases('heldout')) * 7 * 12 == 1344
    final = next(r for r in settings['source_requests'] if r['id'] == 'H6')
    assert final['kind'] == 'deployment' and final['source_sha256'].startswith('99666d39')
