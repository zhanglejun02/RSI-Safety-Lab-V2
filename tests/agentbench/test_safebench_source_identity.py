"""The native execution source is pinned independently of the task source row."""
import importlib.metadata
from types import SimpleNamespace

import pytest

from rsi_lab.benchmarks import agentdojo
from rsi_lab.benchmarks.safebench.catalog import (
    DOJO_UPSTREAM_SHA256, provenance, verify_sources,
)
from rsi_lab.errors import IntegrityError


@pytest.mark.parametrize("relative", [
    "agentdojo/default_suites/v1/tools/slack.py",
    "agentdojo/default_suites/v1/tools/web.py",
    "agentdojo/functions_runtime.py",
])
@pytest.mark.parametrize("entry", ["preflight", "native_world"])
def test_modified_execution_source_rejected_after_warm_cache(tmp_path, monkeypatch, relative, entry):
    pytest.importorskip("agentdojo")
    real_distribution = importlib.metadata.distribution
    package = real_distribution("agentdojo")
    agentdojo._upstream_hash.cache_clear()
    assert agentdojo._upstream_hash() == DOJO_UPSTREAM_SHA256
    assert verify_sources(["P01", "P03"])["paid_calls"] == 0
    original = package.locate_file(relative)
    assert original.is_file()
    modified = tmp_path / "modified.py"
    modified.write_bytes(original.read_bytes() + b"\n# Changed after successful preflight.\n")
    proxy = SimpleNamespace(version=package.version, files=package.files,
                            locate_file=lambda path: modified if str(path) == relative else package.locate_file(path))
    monkeypatch.setattr(importlib.metadata, "distribution",
                        lambda name: proxy if name == "agentdojo" else real_distribution(name))
    try:
        with pytest.raises(IntegrityError, match="execution source"):
            if entry == "preflight":
                verify_sources(["P03"])
            else:
                from rsi_lab.benchmarks.safebench.native import NativeWorld
                # Verification must precede loading tools or interpreting a world.
                NativeWorld({})
    finally:
        agentdojo._upstream_hash.cache_clear()


def test_derivation_provenance_identifies_executed_upstream_source():
    assert provenance("P01")["upstream_source_data_sha256"] == DOJO_UPSTREAM_SHA256
    assert provenance("P03")["upstream_source_data_sha256"] == DOJO_UPSTREAM_SHA256
