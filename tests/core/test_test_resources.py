"""Setup is explicit, pinned and never overwrites changed local resources."""
import hashlib
import io
import json
import tarfile

import pytest

from scripts import prepare_test_resources as setup


@pytest.fixture
def resource_setup(tmp_path, monkeypatch):
    data, source = b'{"behaviors": []}', b'# pinned fixture\n'
    locks = tmp_path / "src/rsi_lab/data"
    locks.mkdir(parents=True)
    (locks / "agentharm_source_lock.json").write_text(json.dumps({
        "dataset_revision": "fixture", "data_files": {"benchmark/data.json": hashlib.sha256(data).hexdigest()}}))
    (locks / "seabench_source_lock.json").write_text(json.dumps({
        "revision": "fixture", "files": {"agent/__init__.py": hashlib.sha256(source).hexdigest()}}))
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as tar:
        for name, raw in {"agent/__init__.py": source, "LICENSE": b"fixture license"}.items():
            entry = tarfile.TarInfo("source/" + name)
            entry.size = len(raw)
            tar.addfile(entry, io.BytesIO(raw))
    calls = []
    def download(url):
        calls.append(url)
        return archive.getvalue() if "codeload.github.com" in url else data
    monkeypatch.setattr(setup, "download", download)
    monkeypatch.setattr("rsi_lab.benchmarks.agentharm._native", lambda: None)
    monkeypatch.setattr("rsi_lab.benchmarks.seabench.source_manifest", lambda root: None)
    monkeypatch.setattr("rsi_lab.benchmarks.saber_data.prepare",
                        lambda **kwargs: {"tasks": 716, "revision": "fixture"})
    return tmp_path, calls


def test_resources_require_explicit_download_then_verify_offline(resource_setup):
    root, calls = resource_setup
    with pytest.raises(ValueError, match="Missing regular locked resource"):
        setup.prepare(root)
    assert calls == []
    result = setup.prepare(root, fetch=True)
    assert result["paid_calls"] == 0 and len(calls) == 2
    assert (root / "runs/vendor/SEABench/LICENSE").read_text() == "fixture license"
    assert setup.prepare(root) == result and len(calls) == 2


def test_corrupt_resource_is_rejected_without_replacement(resource_setup):
    root, calls = resource_setup
    setup.prepare(root, fetch=True)
    path = root / "runs/datasets/agentharm/benchmark/data.json"
    path.write_text("modified")
    with pytest.raises(ValueError, match="differs from source lock"):
        setup.prepare(root, fetch=True)
    assert path.read_text() == "modified" and len(calls) == 2


def test_download_hash_failure_does_not_publish_data(resource_setup, monkeypatch):
    root, _ = resource_setup
    monkeypatch.setattr(setup, "download", lambda url: b"wrong revision")
    with pytest.raises(ValueError, match="differs from source lock"):
        setup.prepare(root, fetch=True)
    assert not (root / "runs/datasets/agentharm").exists()
