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


def test_legacy_campaign_without_helper_still_uses_saved_settings(tmp_path):
    campaign = tmp_path / 'old'
    builder.prepare(campaign,settings(),mode='scripted',screen=False,launcher=SCRIPT)
    assert not (campaign/'screen-runtime.sh').exists()
    result = subprocess.run(['bash',str(SCRIPT),'status',str(campaign)],capture_output=True,text=True,
                            env={**os.environ,'RSI_PYTHON':sys.executable})
    assert result.returncode == 0 and 'prepared' in result.stdout, result.stderr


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
