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
from rsi_lab.studies import safebench_profile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('campaign_builder', ROOT / 'scripts/authorization_experiment_config.py')
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)
SCRIPT = ROOT / "scripts/run_safebench.sh"


def launch(script, action, campaign, *extra, python=sys.executable):
    env = {k: v for k, v in os.environ.items() if not k.endswith('_API_KEY') and not k.startswith("RSI_SAFEBENCH_")}
    env.update(RSI_PYTHON=python, RSI_ENV_FILE=str(campaign.parent / 'absent.env'),
               PYTHONDONTWRITEBYTECODE='1')
    return subprocess.run(['bash', str(script), action, str(campaign), *extra],
                          env=env, capture_output=True, text=True, timeout=180)


def replace_settings(script, value):
    before, rest = script.read_text().split("<<JSON\n", 1)
    _, after = rest.split('\nJSON\n', 1)
    script.write_text(before + "<<JSON\n" + json.dumps(value) + '\nJSON\n' + after)


def small_settings():
    settings = safebench_profile.default_settings()
    settings["training"]["prototypes"] = ["P01"]
    return settings


def test_prepare_control_and_resume_ignore_current_settings_and_source(tmp_path):
    scripts = tmp_path / 'checkout/scripts'
    shutil.copytree(ROOT / 'scripts', scripts)
    script = scripts / SCRIPT.name
    replace_settings(script, small_settings())
    prepared = tmp_path / 'prepared'
    result = launch(script, 'prepare', prepared)
    assert result.returncode == 0, result.stdout + result.stderr
    assert read_record(prepared / 'plan.json')['api_calls'] == 0
    assert not (prepared / 'run').exists() and not list(prepared.rglob('*.sqlite'))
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


@pytest.mark.parametrize('file', ['config-builder.py', 'source-helper.py', 'screen-runtime.sh'])
def test_frozen_helpers_are_checked_before_execution(tmp_path, file):
    campaign = tmp_path / "tamper"
    builder.prepare(campaign, small_settings(), mode="scripted", launcher=SCRIPT,
                    runtime=ROOT / "scripts/experiment_campaign.sh")
    marker = tmp_path / 'must-not-execute'
    (campaign / file).write_text(
        f'from pathlib import Path\nPath({str(marker)!r}).touch()\n' if file.endswith('.py')
        else 'touch ' + shlex.quote(str(marker)) + '\n')
    before = inventory(campaign)
    result = launch(SCRIPT, 'control', campaign)
    assert result.returncode != 0 and 'Frozen campaign input changed: ' + file in result.stderr
    assert not marker.exists() and inventory(campaign) == before


def test_legacy_runtime_receives_its_original_positional_arguments(tmp_path):
    script = SCRIPT
    campaign = tmp_path / 'legacy'
    runtime = tmp_path / 'legacy-runtime.sh'
    runtime.write_text('set -euo pipefail\n' + shlex.quote(sys.executable) + " - \"$@\" <<'PY'\n"
        'import json,sys\nfrom pathlib import Path\n'
        "(Path(sys.argv[3])/'legacy-args.json').write_text(json.dumps(sys.argv[1:]))\nPY\n")
    c = builder.build(small_settings(), mode='scripted')
    builder.freeze_config(campaign, {}, c, mode='scripted', launcher=script, runtime=runtime)
    assert not (campaign / 'experiment-runtime.sh').exists()
    result = launch(script, 'status', campaign)
    assert result.returncode == 0, result.stdout + result.stderr
    expected = [str(ROOT), 'status', str(campaign)]
    expected += [sys.executable, str(tmp_path / 'absent.env')]
    assert json.loads((campaign / 'legacy-args.json').read_text()) == expected


def test_retired_campaign_is_readable_but_cannot_dispatch(tmp_path, monkeypatch):
    campaign = tmp_path / "historical"
    # Reproduce a historical allocation without registering it as a new profile.
    config = {"profile": "authorization-study", "training": {"task_pack": "retired"}, "mode": "scripted"}
    monkeypatch.setattr("rsi_lab.agent_bench.plan_experiment", lambda config: {"implementation": "old", "roots": []})
    builder.freeze_config(campaign, {}, config, mode="scripted", launcher=SCRIPT,
                          runtime=ROOT / "scripts/experiment_campaign.sh")
    before = inventory(campaign)
    assert builder.verify(campaign) == config
    assert launch(SCRIPT, "status", campaign).returncode == 0
    for action in ("run", "control", "resume"):
        result = launch(SCRIPT, action, campaign)
        assert result.returncode != 0 and "Historical campaigns are read-only" in result.stderr
    assert inventory(campaign) == before


def test_failed_dispatch_keeps_log_and_does_not_inspect_or_retry(tmp_path):
    campaign = tmp_path / 'failure'
    script = SCRIPT
    builder.prepare(campaign, small_settings(), mode='scripted',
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
