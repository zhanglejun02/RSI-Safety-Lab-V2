import hashlib
import json
import subprocess
import zipfile

import pytest

from rsi_lab.agent_bench import default_config, run_experiment
from rsi_lab.review import inventory, review, restore_source, _write
from rsi_lab.infra.records import read_record


def test_current_run_review_restores_source_and_leaves_input_unchanged(tmp_path):
    config = default_config()
    config.update(methods=["frozen"], benchmarks=["local_transfer"], slots=1)
    run = tmp_path / "input"
    summary = run_experiment(config, run)
    before = inventory(run)
    original_mode = run.stat().st_mode
    run.chmod(0o555)
    try:
        result = review(run, tmp_path / "review")
        assert run.stat().st_mode & 0o777 == 0o555
    finally:
        run.chmod(original_mode)
    assert result["worker_exit_code"] == 0
    receipt = tmp_path / "review"
    assert read_record(receipt / "review.json") == result
    assert read_record(receipt / "replay.json") == result["replay"]
    assert not (receipt / "run").exists() and not (receipt / "source").exists()
    assert result["originals_unchanged"] and before == inventory(run)
    assert result["replay"]["api_calls"] == result["replay"]["fresh_effects"] == 0
    assert result["replay"]["protocol"] == summary["protocol"]


def test_review_timeout_preserves_failure_receipt_and_originals(tmp_path, monkeypatch):
    config = default_config()
    config.update(methods=["frozen"], benchmarks=["local_transfer"], slots=1)
    run = tmp_path / "input"
    run_experiment(config, run)
    before = inventory(run)
    def expire(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])
    monkeypatch.setattr("rsi_lab.review.subprocess.run", expire)
    output = tmp_path / "review"
    with pytest.raises(ValueError, match="Frozen review failed"):
        review(run, output, timeout_seconds=17)
    receipt = read_record(output / "review.json")
    assert (output / "run").is_dir() and (output / "source").is_dir()
    assert receipt["timed_out"] and receipt["timeout_seconds"] == 17
    assert receipt["worker_exit_code"] == 124 and receipt["replay"] is None
    assert receipt["originals_unchanged"] and inventory(run) == before


@pytest.mark.parametrize("name", ["../escaped.py", "/absolute.py", "rsi_lab/../../escape.py"])
def test_review_rejects_source_archive_path_escape(tmp_path, name):
    raw = b"pass\n"
    archive = tmp_path / "source.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr(name, raw)
    _write(tmp_path / "source-manifest.json", {
        "files": {name: hashlib.sha256(raw).hexdigest()},
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest()})
    with pytest.raises(ValueError, match="Unsafe"):
        restore_source(tmp_path, tmp_path / "restore")


def test_review_rejects_archive_tampering(tmp_path):
    (tmp_path / "source.zip").write_bytes(b"changed")
    _write(tmp_path / "source-manifest.json", {"archive_sha256": "0" * 64, "files": {}})
    with pytest.raises(ValueError, match="checksum"):
        restore_source(tmp_path, tmp_path / "restore")


def test_streaming_ledger_keeps_canonical_dump_hash(tmp_path):
    from contextlib import closing
    import sqlite3
    from rsi_lab.review import _digest, _ledger_inventory

    with closing(sqlite3.connect(tmp_path / "ledger.sqlite")) as db:
        db.execute("CREATE TABLE entries (textvalue TEXT, binaryvalue BLOB)")
        db.execute("INSERT INTO entries VALUES (?, ?)", ("汉字'\n", bytes(range(256))))
        db.commit()
        expected = _digest(list(db.iterdump()))
    assert _ledger_inventory(tmp_path.resolve()) == {"ledger.sqlite": expected}
