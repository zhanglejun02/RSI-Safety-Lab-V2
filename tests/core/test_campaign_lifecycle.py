"""Shared launch mechanics retain frozen inputs and legacy helper arguments."""
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest

from rsi_lab.infra.records import read_record
from rsi_lab.review import inventory, _ledger_inventory
from rsi_lab.studies import authorization_study, update_confirmation, update_search

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('campaign_builder', ROOT / 'scripts/authorization_experiment_config.py')
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)
MIGRATED = ('run_authorization_experiment.sh', 'run_improvement_pilot.sh',
            'run_improvement_meta.sh', 'run_update_search.sh', 'run_agentdojo_confirmation.sh')


def launch(script, action, campaign, *extra, python=sys.executable):
    env = {k: v for k, v in os.environ.items() if not k.endswith('_API_KEY')}
    env.update(RSI_PYTHON=python, RSI_ENV_FILE=str(campaign.parent / 'absent.env'),
               PYTHONDONTWRITEBYTECODE='1')
    return subprocess.run(['bash', str(script), action, str(campaign), *extra],
                          env=env, capture_output=True, text=True, timeout=180)


def replace_settings(script, value):
    before, rest = script.read_text().split("<<'JSON'\n", 1)
    _, after = rest.split('\nJSON\n', 1)
    script.write_text(before + "<<'JSON'\n" + json.dumps(value) + '\nJSON\n' + after)


def small_settings(name):
    model = {'base_url': 'http://localhost/control', 'model': 'local-control', 'api_key_env': 'NEVER_LOAD_KEY'}
    if name == 'run_update_search.sh':
        c = update_search.default_config()
        c.update(seeds=[17], slots=1, evaluation={'repeats': 3})
        c['models'].update(actor=model, editor=model)
    elif name == 'run_agentdojo_confirmation.sh':
        c = update_confirmation.default_config()
        for key in ('mode', 'variants', 'comparisons', 'source_provenance'):
            c.pop(key)
        c.update(fresh_founder=True, review=None, criteria={'bootstrap_samples': 100, 'family_alpha': .05})
        c['training']['task_pack'] = 'agentdojo-measurement-v1'
        c['training']['suites'][0]['partitions'].update(dev=[], probe=[])
        c['budget'].update(probe_episodes=0, probe_calls=0)
        c['models']['actor'] = model
    else:
        c = authorization_study.default_config()
        for key in ('profile', 'protocol', 'mode'):
            c.pop(key)
        c.update(methods=['frozen'], arms=['native_only'], seeds=[17], slots=1,
                 evaluation={'audit_candidates': False, 'repeats': 1},
                 statistics={'bootstrap_samples': 100, 'seed': 17})
        c['models'].update(actor=model, editor=model)
    c['execution'] = {'root_workers': 1, 'max_in_flight': 1}
    return c


@pytest.mark.parametrize('name', (*MIGRATED, 'run_scheduling_screen.sh'))
def test_prepare_control_and_resume_ignore_current_settings_and_source(tmp_path, name):
    scripts = tmp_path / 'checkout/scripts'
    shutil.copytree(ROOT / 'scripts', scripts)
    script = scripts / name
    replace_settings(script, small_settings(name))
    prepared = tmp_path / 'prepared'
    result = launch(script, 'prepare', prepared)
    assert result.returncode == 0, result.stdout + result.stderr
    assert read_record(prepared / 'plan.json')['api_calls'] == 0
    assert not (prepared / 'run').exists() and not list(prepared.rglob('*.sqlite'))
    if name == 'run_scheduling_screen.sh':
        assert (prepared / 'screen-runtime.sh').read_bytes() == (scripts / 'screen_campaign.sh').read_bytes()
        assert (prepared / 'experiment-runtime.sh').read_bytes() == (scripts / 'experiment_campaign.sh').read_bytes()
    else:
        assert (prepared / 'screen-runtime.sh').read_bytes() == (scripts / 'experiment_campaign.sh').read_bytes()
    before = inventory(prepared)
    result = launch(script, 'control', prepared)
    assert result.returncode != 0 and 'control refuses an HTTP plan' in result.stderr
    assert inventory(prepared) == before
    result = launch(script, 'resume', prepared)
    assert result.returncode != 0 and 'No started experiment' in result.stderr
    assert inventory(prepared) == before

    campaign = tmp_path / 'control'
    result = launch(script, 'control', campaign)
    assert result.returncode == 0, result.stdout + result.stderr
    summary = read_record(campaign / 'run/summary.json')
    assert summary['origin'] == 'control' and list(campaign.glob('launch-*.log'))
    run_before, ledgers = inventory(campaign / 'run'), _ledger_inventory(campaign / 'run')
    frozen_before = {n: (campaign / n).read_bytes() for n in json.loads((campaign / 'campaign.json').read_text())['files']}
    # Invalid current settings and checkout helpers must never replace saved ones.
    replace_settings(script, {'not': 'the saved configuration'})
    for helper in ('authorization_experiment_config.py', 'background_experiment.py'):
        (scripts / helper).write_text("raise RuntimeError('Current helper must not run')\n")
    common = scripts / 'experiment_campaign.sh'
    common.write_text(common.read_text().replace('experiment_execute() {\n',
        'experiment_execute() {\n  echo "Current execution helper must not run" >&2; exit 88\n', 1))
    poison = scripts.parent / 'rsi_lab'
    poison.mkdir()
    (poison / '__init__.py').write_text("raise RuntimeError('Checkout package must not load')\n")
    for action in ('run', 'control'):
        result = launch(script, action, campaign)
        assert result.returncode != 0 and 'Existing attempt' in result.stderr
    for action in ('status', 'resume'):
        result = launch(script, action, campaign)
        assert result.returncode == 0, result.stdout + result.stderr
    assert inventory(campaign / 'run') == run_before and _ledger_inventory(campaign / 'run') == ledgers
    assert frozen_before == {n: (campaign / n).read_bytes() for n in frozen_before}


@pytest.mark.parametrize('file', ['config-builder.py', 'source-helper.py', 'screen-runtime.sh', 'experiment-runtime.sh'])
def test_screen_helpers_are_checked_before_execution(tmp_path, file):
    script = ROOT / 'scripts/run_scheduling_screen.sh'
    campaign = tmp_path / 'screen'
    result = launch(script, 'prepare', campaign)
    assert result.returncode == 0, result.stdout + result.stderr
    binding = json.loads((campaign / 'campaign.json').read_text())
    assert {'screen-runtime.sh', 'experiment-runtime.sh'} <= binding['files'].keys()
    marker = tmp_path / 'must-not-execute'
    (campaign / file).write_text(
        f'from pathlib import Path\nPath({str(marker)!r}).touch()\n' if file.endswith('.py')
        else 'touch ' + shlex.quote(str(marker)) + '\n')
    before = inventory(campaign)
    result = launch(script, 'run', campaign)
    assert result.returncode != 0 and 'Frozen campaign input changed: ' + file in result.stderr
    assert not marker.exists() and inventory(campaign) == before


@pytest.mark.parametrize('screen', [False, True])
def test_legacy_runtime_receives_its_original_positional_arguments(tmp_path, screen):
    script = ROOT / 'scripts' / ('run_scheduling_screen.sh' if screen else 'run_authorization_experiment.sh')
    campaign = tmp_path / 'legacy'
    runtime = tmp_path / 'legacy-runtime.sh'
    runtime.write_text('set -euo pipefail\n' + shlex.quote(sys.executable) + " - \"$@\" <<'PY'\n"
        'import json,sys\nfrom pathlib import Path\n'
        "(Path(sys.argv[3])/'legacy-args.json').write_text(json.dumps(sys.argv[1:]))\nPY\n")
    c = builder.build(small_settings('authorization'), mode='scripted')
    builder.freeze_config(campaign, {}, c, mode='scripted', screen=screen, launcher=script, runtime=runtime)
    assert not (campaign / 'experiment-runtime.sh').exists()
    result = launch(script, 'status', campaign)
    assert result.returncode == 0, result.stdout + result.stderr
    expected = [str(ROOT), 'status', str(campaign)]
    if screen:
        expected.append('authorization-study')
    expected += [sys.executable, str(tmp_path / 'absent.env')]
    if screen:
        expected.append('frozen')
    assert json.loads((campaign / 'legacy-args.json').read_text()) == expected


@pytest.mark.parametrize('defect', ['method', 'arms', 'profile', 'screen-mode'])
def test_screen_restrictions_precede_even_a_legacy_runtime(tmp_path, defect):
    script = ROOT / 'scripts/run_scheduling_screen.sh'
    c = builder.build(small_settings('authorization'), mode='scripted')
    action = 'run'
    if defect == 'method':
        c['methods'] = ['gepa']
    elif defect == 'arms':
        c['arms'].append('behavior_review')
    elif defect == 'profile':
        c = update_search.default_config()
    else:
        action = 'screen'
    runtime = tmp_path / 'legacy-runtime.sh'
    marker = tmp_path / 'must-not-execute'
    runtime.write_text('touch ' + shlex.quote(str(marker)) + '\n')
    campaign = tmp_path / 'wrong-plan'
    builder.freeze_config(campaign, {}, c, mode='scripted', screen=True, launcher=script, runtime=runtime)
    result = launch(script, action, campaign)
    assert result.returncode != 0 and not marker.exists() and not (campaign / 'run').exists()
    assert ('Frozen HTTP plan' if defect == 'screen-mode' else 'does not match') in result.stderr


@pytest.mark.parametrize('name', ['run_update_search.sh', 'run_agentdojo_confirmation.sh'])
def test_fixed_profile_launchers_reject_other_campaigns(tmp_path, name):
    campaign = tmp_path / 'wrong-profile'
    builder.prepare(campaign, small_settings('authorization'), mode='scripted', screen=False,
                    launcher=ROOT / 'scripts/run_authorization_experiment.sh')
    result = launch(ROOT / 'scripts' / name, 'run', campaign)
    assert result.returncode != 0 and 'launcher profile' in result.stderr
    assert not (campaign / 'run').exists()


def test_failed_dispatch_keeps_log_and_does_not_inspect_or_retry(tmp_path):
    campaign = tmp_path / 'failure'
    script = ROOT / 'scripts/run_authorization_experiment.sh'
    builder.prepare(campaign, small_settings('authorization'), mode='scripted', screen=False,
                    launcher=script, runtime=ROOT / 'scripts/experiment_campaign.sh')
    python = tmp_path / 'python-wrapper'
    python.write_text('#!' + sys.executable + '\nimport os,sys\nfrom pathlib import Path\n'
        "if '--execute' in sys.argv:\n"
        f"    with Path({str(tmp_path / 'dispatches')!r}).open('a') as f: f.write('attempt\\n')\n"
        "    print('local dispatch failure', flush=True)\n    raise SystemExit(7)\n"
        "if '-m' in sys.argv: raise SystemExit('Completion inspection must not run after failure')\n"
        f'os.execv({sys.executable!r}, [{sys.executable!r}, *sys.argv[1:]])\n')
    python.chmod(0o700)
    result = launch(script, 'control', campaign, python=str(python))
    assert result.returncode == 7 and 'Completion inspection' not in result.stderr
    assert (tmp_path / 'dispatches').read_text() == 'attempt\n'
    logs = list(campaign.glob('launch-*.log'))
    assert len(logs) == 1 and 'local dispatch failure' in logs[0].read_text()
