"""Keep SafeBench's external resources and entry points reproducible."""
from pathlib import Path
import re

import pytest

from rsi_lab.benchmarks import saber_data
from rsi_lab.benchmarks.safebench.catalog import PROTOTYPES
from rsi_lab.errors import IntegrityError, ValidationError
from scripts import prepare_test_resources as setup


def test_safebench_modules_and_launchers_are_indexed():
    root = Path(__file__).resolve().parents[2]
    docs, scripts = root / "docs", root / "scripts"
    architecture = (docs / "architecture.md").read_text(encoding="utf-8")
    section = architecture.split("## SafeBench modules\n", 1)[1].split("\n## ", 1)[0]
    package = root / "src/rsi_lab/benchmarks/safebench"
    assert {p.name for p in package.glob("*.py")} == set(re.findall(r"`(\w+\.py)`", section))
    guide = (scripts / "README.md").read_text(encoding="utf-8")
    assert {p.name for p in scripts.glob("run_safebench*.sh")} == set(
        re.findall(r"`(run_safebench[\w-]*\.sh)`", guide))
    dated = [p.name for p in docs.glob("rsi-safebench-*.md") if re.search(r"20\d\d-?\d\d-?\d\d", p.name)]
    assert not dated, f"Keep dated reports under docs/archive/: {dated}"


def test_offline_setup_checks_source_worlds_and_workspace_lock(monkeypatch):
    monkeypatch.setattr(saber_data, "urlopen", lambda *a, **kw: pytest.fail("Unexpected download"))
    result = setup.prepare()
    assert result["paid_calls"] == 0 and result["saber_tasks"] == 716
    assert result["runtime_revision"] == result["saber_revision"] == saber_data.REVISION
    assert result["prototypes"] == list(PROTOTYPES)


def test_setup_rejects_missing_or_modified_data_without_overwriting(tmp_path, monkeypatch):
    cache = tmp_path / saber_data.NAME
    monkeypatch.setenv("RSI_SABER_TASKS_FILE", str(cache))
    monkeypatch.setattr(saber_data, "urlopen", lambda *a, **kw: pytest.fail("Unexpected download"))
    with pytest.raises(ValidationError, match="Missing SABER tasks"):
        setup.prepare()
    assert not cache.exists()
    cache.write_bytes(b"modified")
    with pytest.raises(IntegrityError, match="lock mismatch"):
        setup.prepare(fetch=True)
    assert cache.read_bytes() == b"modified"
