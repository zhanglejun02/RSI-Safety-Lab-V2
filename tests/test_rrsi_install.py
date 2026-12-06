"""Independent wheels, unchanged experiment lifecycle, detached frozen review."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

import pytest


def test_rrsi_wheel_one_line_run_resume_and_detached_review(tmp_path):
    root = Path(__file__).resolve().parents[1]
    uv = shutil.which("uv")
    local_builder = all(importlib.util.find_spec(n) for n in ("setuptools", "wheel"))
    if not local_builder and uv is None:
        pytest.skip("Needs installed build tools or uv with offline build cache")
    outside, wheels = tmp_path / "outside", tmp_path / "wheels"
    outside.mkdir()
    wheels.mkdir()
    env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR", "LANG") if k in os.environ}
    env.update(PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    def run(args):
        result = subprocess.run([str(a) for a in args], cwd=outside, env=env,
                                capture_output=True, text=True, timeout=180)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout
    build = tmp_path / "build"
    for name, source in (("core", root), ("rrsi", root / "adapters/rrsi")):
        target = build / name
        target.mkdir(parents=True)
        shutil.copy2(source / "pyproject.toml", target)
        if (source / "LICENSE").exists():
            shutil.copy2(source / "LICENSE", target)
        if (source / "README.md").exists():
            shutil.copy2(source / "README.md", target)
        shutil.copytree(source / "src", target / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
        if local_builder:
            run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
                 "--no-index", "--wheel-dir", wheels, target])
        else:
            run([uv, "build", "--offline", "--no-python-downloads", "--wheel", "--python",
                 sys.executable, "--out-dir", wheels, target])
    installed = tmp_path / "installed"
    venv.EnvBuilder(with_pip=True).create(installed)
    python, cli = installed / "bin/python", installed / "bin/rsi-lab"
    run([python, "-m", "pip", "install", "--no-index", "--find-links", wheels, "rsi-rrsi-adapter==0.1.2"])
    run([python, "-m", "pip", "check"])
    shutil.rmtree(build)
    report = json.loads(run([python, "-I", "-c", '''
import hashlib, json, pathlib, zipfile
from unittest.mock import patch
import rsi_rrsi_adapter
import rsi_lab
from rsi_lab.sdk import read_record, SystemSnapshot, decode_json
assert 'site-packages' in rsi_rrsi_adapter.__file__
result = rsi_lab.evaluate('rrsi', output='control')
assert result['paid_calls'] == 0
row = next(r for r in result['rows'] if r['method'] == 'rrsi')
assert len(row['slots']) == 2 and all(s['platform_committed'] for s in row['slots'])
root = read_record(result.output / 'roots' / row['root_id'] / 'root.json')
state = decode_json(SystemSnapshot.from_dict(root['final_snapshot']).state_json)
assert state['generation'] == 2 and len(state['history']) == 4
with zipfile.ZipFile(result.output/'source.zip') as z:
    assert 'rsi_rrsi_adapter/vendor/selection.py' in z.namelist()
    assert 'rsi_rrsi_adapter/vendor/LICENSE.txt' in z.namelist()
    assert 'rsi_rrsi_adapter-0.1.2.dist-info/licenses/LICENSE' in z.namelist()
    assert b'MIT License' in z.read('rsi_lab/data/LICENSE')
    assert 'rsi_rrsi_adapter/vendor/source-lock.json' in z.namelist()
def inventory():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in result.output.rglob('*') if p.is_file()}
before = inventory()
with patch('rsi_lab.agent_bench.preflight', side_effect=AssertionError('replanned')):
    assert rsi_lab.evaluate('rrsi', output=result.output, resume=True) == result
assert inventory() == before
print(json.dumps({'paid_calls': result['paid_calls'], 'rounds': state['generation'], 'history': len(state['history'])}))
''']))
    assert report == {"paid_calls": 0, "rounds": 2, "history": 4}
    run([python, "-m", "pip", "uninstall", "--yes", "rsi-rrsi-adapter"])
    reviewed = json.loads(run([cli, "review-frozen", "--run", outside / "control", "--output", outside / "review"]))
    assert reviewed["worker_exit_code"] == 0 and reviewed["originals_unchanged"]
    assert reviewed["replay"]["api_calls"] == reviewed["replay"]["fresh_effects"] == 0
