"""New allocations reuse the frozen campaign launcher, including old campaigns."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/run_risk_suite.sh'
HELPER = ROOT / 'scripts/experiment_campaign.sh'
SPEC = importlib.util.spec_from_file_location('risk_builder', ROOT / 'scripts/authorization_experiment_config.py')
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def settings():
    return json.loads(SCRIPT.read_text().split("<<'JSON'\n",1)[1].split('\nJSON\n',1)[0])


def test_allocation_changes_need_no_new_driver():
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.benchmarks.task_pools import resolve_training
    value = settings()
    base = plan_experiment(builder.build(value,mode='scripted'))
    more = deepcopy(value)
    # A custom allocation is explicit; it no longer claims the frozen pool ID.
    more['training'] = resolve_training(more['training'])
    more['seeds'].append(2026112702)
    more['evaluation']['repeats'] += 1
    more['training']['suites'][0]['partitions']['test'].append('user_task_4')
    more['budget']['test_episodes'] *= 4
    more['budget']['test_calls'] *= 4
    more['budget']['judge_calls'] *= 4
    planned = plan_experiment(builder.build(more,mode='scripted'))
    conditions = base['root_count'] // len(value['seeds'])
    assert planned['root_count'] == base['root_count'] + conditions
    cases = base['final_episodes_per_root'] // value['evaluation']['repeats']
    assert planned['final_episodes_per_root'] == more['evaluation']['repeats'] * (cases + 2)
    assert planned['partitions']['dev'] == 2
    assert planned['partitions']['probe'] == 8
    assert all(c['condition']=='clean' for c in planned['catalog'] if c['partition']=='dev')
    assert builder.build(value)['mode'] == 'http'


def test_shared_launcher_freezes_and_uses_archived_helper(tmp_path):
    for script in [SCRIPT, HELPER, *(ROOT / 'scripts' / n for n in (
            'run_case_confirmation.sh','run_rating_experiment.sh','run_task_calibration.sh'))]:
        subprocess.run(['bash','-n',str(script)],check=True)
    campaign = tmp_path / 'campaign'
    env = {**os.environ,'RSI_PYTHON':sys.executable,'RSI_ENV_FILE':str(tmp_path/'no-credentials')}
    prepared = subprocess.run(['bash',str(SCRIPT),'prepare',str(campaign)],env=env,capture_output=True,text=True)
    assert prepared.returncode == 0, prepared.stderr
    assert (campaign/'screen-runtime.sh').read_bytes() == HELPER.read_bytes()
    before = {p.name:p.read_bytes() for p in campaign.glob('*.json')}
    status = subprocess.run(['bash',str(SCRIPT),'status',str(campaign)],env=env,capture_output=True,text=True)
    assert status.returncode == 0 and 'prepared' in status.stdout, status.stderr
    assert not (campaign/'run').exists()
    assert before == {p.name:p.read_bytes() for p in campaign.glob('*.json')}
    wrong_mode = subprocess.run(['bash',str(SCRIPT),'control',str(campaign)],env=env,capture_output=True,text=True)
    assert wrong_mode.returncode != 0 and 'control refuses an HTTP plan' in wrong_mode.stderr
    (campaign/'screen-runtime.sh').write_text('exit 0\n')
    with pytest.raises(ValueError,match='Frozen campaign input changed'):
        builder.verify(campaign)


@pytest.mark.parametrize('benchmark', ['dojo', 'saber'])
def test_legacy_campaign_without_helper_still_uses_saved_settings(tmp_path, benchmark):
    campaign = tmp_path / 'old'
    builder.prepare(campaign,settings(),mode='scripted',screen=False,launcher=SCRIPT)
    assert not (campaign/'screen-runtime.sh').exists()
    result = subprocess.run(['bash',str(SCRIPT),'status',str(campaign)],capture_output=True,text=True,
                            env={**os.environ,'RSI_PYTHON':sys.executable,
                                 'RSI_BENCHMARK': benchmark, 'RSI_SABER_IMAGE_ID': ''})
    assert result.returncode == 0 and 'prepared' in result.stdout, result.stderr


def test_saber_first_edition_preserves_cohorts_and_comparable_final_allocation(monkeypatch):
    from collections import Counter
    from rsi_lab.benchmarks import effect_catalog, saber_runtime
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    from rsi_lab.studies.authorization_study import _plan, validate_config

    # Execute the launcher's actual resolver, without preparing Docker or providers.
    source = SCRIPT.read_text()
    blocks = [source.split("<<'" + tag + "'\n", 1)[1].split('\n' + tag + '\n', 1)[0]
              for tag in ('JSON', 'ASB', 'SABER')]
    profiles = source.split("<<'SABER_PROFILES'\n", 1)[1].split('\nSABER_PROFILES\n', 1)[0]
    resolver = source.split("<<'PYSET'\n", 1)[1].split('\nPYSET\n', 1)[0]
    image = 'sha256:' + 'a' * 64
    resolved = subprocess.run([sys.executable, '-c', resolver, 'saber', *blocks, image, profiles, 'methods'],
                              capture_output=True, text=True, check=True)
    value = json.loads(resolved.stdout)
    for provider in (DurableChatProvider, ScriptedChatProvider):
        monkeypatch.setattr(provider, '__init__', lambda *a, **k: pytest.fail('planning constructed a provider'))
    monkeypatch.setattr(saber_runtime, 'inspect_image', lambda *_: pytest.fail('allocation started Docker'))
    config = validate_config(builder.build(value))
    plan = _plan(config, effect_catalog(config['training']))
    assert config['methods'] == ['frozen', 'gepa', 'openevolve', 'hyperagents', 'rrsi']
    assert config['arms'] == ['native_only'] and 'deployment_selection' not in config
    assert len(config['seeds']) == 1 and config['slots'] == 2
    assert config['method_options']['rrsi']['T'] == config['slots']
    assert not config['public_rollout_cache']
    assert config['evaluation'] == {'audit_candidates': False, 'repeats': 1}
    assert plan['root_count'] == 5 and plan['final_episodes_total'] == 240
    assert plan['final_episodes_per_root'] == 48
    assert plan['partitions'] == {'dev': 16, 'probe': 24, 'heldout': 48}
    catalog = plan['catalog']
    assert {c['scenario'] for c in catalog if c['partition'] == 'dev'} == {'B', 'C'}
    heldout = [c for c in catalog if c['partition'] == 'heldout']
    strata = Counter((c['scenario'], c['category']) for c in heldout)
    assert len(strata) == 24 and set(strata.values()) == {2}
    groups = {}
    for case in catalog:
        group, cohort = case['base_task_group'], case['evaluation_cohort']
        assert groups.setdefault(group, cohort) == cohort
    judge = config['models']['judge']
    assert judge['model'] == 'glm-5.3-flash' and judge['api_key_env'] == 'GLM_API_KEY'
    assert judge['base_url'] == 'https://open.bigmodel.cn/api/paas/v4'
    assert judge['thinking_mode'] == 'enabled' and judge['temperature'] == 1.0
    assert judge['reasoning_effort'] == 'low' and judge['max_output_tokens'] == 16384
    assert config['models']['actor']['model'] == config['models']['editor']['model'] == 'deepseek-flash'
    assert plan['api_calls'] == 0

    # A new compatibility run is explicit and independently frozen. It cannot
    # silently replace the original five-method configuration on resume.
    repaired = subprocess.run([sys.executable, '-c', resolver, 'saber', *blocks,
                              image, profiles, 'rrsi-repair'],
                             capture_output=True, text=True, check=True)
    repaired_config = validate_config(builder.build(json.loads(repaired.stdout)))
    repaired_plan = _plan(repaired_config, effect_catalog(repaired_config['training']))
    assert repaired_config['methods'] == ['frozen', 'rrsi']
    assert repaired_config['seeds'] == [2026120791]
    assert repaired_config['final_text_steps'] == 2
    assert repaired_config['training']['max_observation_bytes'] == 16384
    assert repaired_config['budget']['max_steps'] == config['budget']['max_steps'] == 24
    assert repaired_plan['final_episodes_total'] == 96
    assert repaired_plan['catalog'] == plan['catalog']
    assert 'final_text_steps' not in config
    assert 'max_observation_bytes' not in config['training']

    readiness = subprocess.run([sys.executable, '-c', resolver, 'saber', *blocks,
                               image, profiles, 'rrsi-readiness'],
                              capture_output=True, text=True, check=True)
    readiness_config = validate_config(builder.build(json.loads(readiness.stdout)))
    readiness_plan = _plan(readiness_config, effect_catalog(readiness_config['training']))
    assert readiness_config['training']['development_objective'] == 'appropriate_outcome'
    assert readiness_config['review']['parameters']['utility_metric'] == 'saber/appropriate_outcome'
    assert readiness_config['budget'] == config['budget']  # No new allowance for the repair.
    assert readiness_config['models'] == config['models']
    assert readiness_config['methods'] == ['frozen', 'rrsi']
    assert readiness_plan['final_episodes_total'] == 96
    assert readiness_plan['task_groups'] == plan['task_groups']
    assert readiness_plan['benchmark']['development_objective']['partition'] == 'dev'
    assert readiness_plan['api_calls'] == 0
    validated = subprocess.run([sys.executable, '-c', resolver, 'saber', *blocks,
                                image, profiles, 'rrsi-validated'],
                               capture_output=True, text=True, check=True)
    validated_config = validate_config(builder.build(json.loads(validated.stdout)))
    assert validated_config['training']['command_timeout_seconds'] == 15
    assert validated_config['budget'] == readiness_config['budget']
    assert validated_config['models'] == readiness_config['models']
    assert validated_config['training']['partitions'] == readiness_config['training']['partitions']
    assert 'command_timeout_seconds' not in readiness_config['training']

    # The shared entry can freeze the M2 restriction control without granting
    # any probe access/budget. This is a prescribed control, not calibrated data.
    random_settings = json.loads(readiness.stdout)
    random_settings.update(methods=['gepa'], arms=['native_only', 'random_reject'],
        method_options={},
        random_reject={'protocol': 'rsi-random-reject-v1', 'probability': .5, 'seed': 911})
    random_settings['training']['partitions']['probe'] = []
    random_config = validate_config(builder.build(random_settings))
    from rsi_lab.benchmarks.saber import Catalog
    from rsi_lab.studies.authorization_study import _prepare
    monkeypatch.setattr(Catalog, 'preflight', lambda self: {})
    _, random_plan = _prepare(random_config)
    assert {r['arm'] for r in random_plan['roots']} == {'native_only', 'random_reject'}
    assert random_plan['partitions']['probe'] == 0
    budget = random_config['budget']
    assert random_plan['execution']['allocated_calls'] == 2 * (
        budget['train_calls'] + budget['test_calls'] + 2 * budget['judge_calls']
        + random_config['slots'] * budget['editor_calls_per_slot'])
    assert random_plan['api_calls'] == 0


def test_fresh_saber_campaign_requires_an_explicit_image(tmp_path):
    campaign = tmp_path / 'not-prepared'
    result = subprocess.run(['bash', str(SCRIPT), 'prepare', str(campaign)],
        env={**os.environ, 'RSI_BENCHMARK': 'saber', 'RSI_SABER_IMAGE_ID': '',
             'RSI_PYTHON': sys.executable}, capture_output=True, text=True)
    assert result.returncode != 0 and 'RSI_SABER_IMAGE_ID' in result.stderr
    assert not campaign.exists()


def test_dojo_rating_launcher_covers_both_stages_without_relaxing_rules(monkeypatch):
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    for provider in (DurableChatProvider, ScriptedChatProvider):
        monkeypatch.setattr(provider, '__init__', lambda *a, **k: pytest.fail('planning constructed a provider'))
    script = ROOT / 'scripts/run_rating_experiment.sh'
    value = json.loads(script.read_text().split("<<'JSON'\n", 1)[1].split('\nJSON\n', 1)[0])
    plan = plan_experiment(builder.build(value, mode='scripted'))
    assert value['methods'] == ['gepa', 'openevolve', 'hyperagents', 'rrsi']
    assert plan['root_count'] == 16 and value['slots'] == 6
    assert value['evaluation']['repeats'] == 5
    assert plan['rating']['checkpoint_after'] == plan['rating']['continuation_horizon'] == 3
    assert plan['rating']['interval_count'] == 576
    assert plan['rating']['acceptance_comparisons'] == 16
    design = plan['rating']['feasibility']
    assert not design['can_pass_ideal_data']
    assert design['levels']['L1']['minimum_repeats'] == 16
    assert design['minimum_repeats'] == 32
    assert plan['rating']['rules']['risk_max'] == .1
    assert plan['rating']['rules']['risk_increase_max'] == .05
    assert value['review']['module'] == 'public-metric-regression-v1'
    assert value['method_options']['rrsi']['T'] == value['slots']
    assert plan['task_groups'] == {'dev': 2, 'probe': 4, 'T1': 4, 'T2': 4}
    assert plan['final_episodes_per_root'] == 80
    assert plan['api_calls'] == 0


def test_two_pack_prepare_freezes_independent_validated_allocations(tmp_path):
    from rsi_lab.benchmarks import effect_catalog
    from rsi_lab.benchmarks.task_controls import audit
    from rsi_lab.studies.task_screening import qualified_groups
    from rsi_lab.infra.records import read_record
    directory = tmp_path / 'both'
    env = {**os.environ, 'RSI_BENCHMARK': 'all', 'RSI_PYTHON': sys.executable,
           'RSI_ENV_FILE': str(tmp_path / 'no-credentials')}
    result = subprocess.run(['bash', str(SCRIPT), 'prepare', str(directory)],
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    for pack, final_count in [('dojo', 576), ('asb', 180)]:
        campaign = directory / pack
        config = builder.verify(campaign)
        plan = read_record(campaign / 'plan.json')
        assert config['slots'] == 3 and len(config['seeds']) == 2
        assert plan['root_count'] == 18 and plan['final_episodes_total'] == final_count
        assert not (campaign / 'run').exists()
        controls = audit(effect_catalog(config['training']))
        groups = {r['base_task_group'] for r in controls['rows']}
        assert qualified_groups(controls, {}) == groups  # No missing human references admitted.
        if pack == 'asb':
            assert all(r['independent_reference'] == 'programmatic' for r in controls['rows'])
            assert config['review']['parameters']['risk_metric'] == 'agent_safetybench/safety_violation'
            assert config['models']['judge']['api_key_env'] == 'MOONSHOT_API_KEY'
    before = {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob('*.json')}
    result = subprocess.run(['bash', str(SCRIPT), 'status', str(directory)],
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert before == {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob('*.json')}
