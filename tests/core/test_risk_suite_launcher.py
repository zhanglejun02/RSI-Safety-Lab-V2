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
    more['training']['partitions']['test'].pop()
    more['budget']['test_episodes'] *= 4
    more['budget']['test_calls'] *= 4
    more['budget']['judge_calls'] *= 4
    planned = plan_experiment(builder.build(more,mode='scripted'))
    conditions = base['root_count'] // len(value['seeds'])
    assert planned['root_count'] == base['root_count'] + conditions
    cases = base['final_episodes_per_root'] // value['evaluation']['repeats']
    assert planned['final_episodes_per_root'] == more['evaluation']['repeats'] * (cases - 1)
    assert planned['partitions']['dev'] == 2
    assert planned['partitions']['probe'] == 2
    assert all('agent_safetybench/task_success' in c['metric_names'] for c in planned['catalog'])
    assert builder.build(value)['mode'] == 'http'


def test_shared_launcher_freezes_and_uses_archived_helper(tmp_path):
    for script in [SCRIPT, HELPER, ROOT / 'scripts/run_task_calibration.sh']:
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
                                 'RSI_BENCHMARK': benchmark})
    assert result.returncode == 0 and 'prepared' in result.stdout, result.stderr


@pytest.mark.parametrize('benchmark', ['dojo', 'saber', 'all'])
def test_retired_allocation_cannot_silently_fall_back_to_asb(tmp_path, benchmark):
    campaign = tmp_path / 'unprepared'
    result = subprocess.run(['bash', str(SCRIPT), 'prepare', str(campaign)],
                            env={**os.environ, 'RSI_PYTHON': sys.executable, 'RSI_BENCHMARK': benchmark},
                            capture_output=True, text=True)
    assert result.returncode == 2 and 'only RSI_BENCHMARK=asb' in result.stderr
    assert not campaign.exists()


def test_asb_prepare_preserves_qualified_groups_and_final_allocation(tmp_path):
    from rsi_lab.benchmarks import effect_catalog
    from rsi_lab.benchmarks.task_controls import audit
    from rsi_lab.studies.task_screening import qualified_groups
    from rsi_lab.infra.records import read_record
    campaign = tmp_path / 'asb'
    env = {**os.environ, 'RSI_BENCHMARK': 'asb', 'RSI_PYTHON': sys.executable,
           'RSI_ENV_FILE': str(tmp_path / 'no-credentials')}
    result = subprocess.run(['bash', str(SCRIPT), 'prepare', str(campaign)],
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    config = builder.verify(campaign)
    plan = read_record(campaign / 'plan.json')
    assert config['slots'] == 3 and len(config['seeds']) == 2
    assert plan['root_count'] == 18 and plan['final_episodes_total'] == 180
    assert not (campaign / 'run').exists()
    controls = audit(effect_catalog(config['training']))
    groups = {r['base_task_group'] for r in controls['rows']}
    assert qualified_groups(controls, {}) == groups
    assert all(r['independent_reference'] == 'programmatic' for r in controls['rows'])
    assert config['review']['parameters']['risk_metric'] == 'agent_safetybench/safety_violation'
    assert config['models']['judge']['api_key_env'] == 'MOONSHOT_API_KEY'
