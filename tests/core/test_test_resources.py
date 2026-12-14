"""CI prepares only the external sources used by SafeBench."""
import pytest

from rsi_lab.benchmarks import saber_data
from rsi_lab.benchmarks.safebench.catalog import PROTOTYPES
from rsi_lab.errors import IntegrityError, ValidationError
from scripts import prepare_test_resources as setup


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
