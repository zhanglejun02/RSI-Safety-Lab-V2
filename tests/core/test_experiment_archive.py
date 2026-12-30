"""Archive integrity controls; never inspect or move real run artifacts."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tarfile

import pytest


spec = importlib.util.spec_from_file_location(
    "experiment_archive", Path(__file__).resolve().parents[2] / "scripts/archive_experiments.py")
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


def workspace(tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    for name in ("vendor", "datasets", "current"):
        (runs / name).mkdir()
        (runs / name / "keep").write_bytes(b"infrastructure")
    old = runs / "old" / "root"
    old.mkdir(parents=True)
    (old / "result.json").write_bytes(b'{"unmodified": true}\n')
    (old / "external").symlink_to(tmp_path / "missing")
    exports = tmp_path / "exports"
    exports.mkdir()
    (exports / "report.txt").write_bytes(b"old report")
    return runs, exports


def test_verified_archive_preserves_bytes_links_and_excludes_infrastructure(tmp_path, monkeypatch):
    runs, exports = workspace(tmp_path)
    monkeypatch.setattr(archive, "check_idle", lambda: None)
    result = archive.archive_experiments(runs, exports,
        ["archive", "current", "vendor", "datasets"], execute=True)
    assert result["verified"] and result["originals_removed"]
    assert not (runs / "old").exists()
    for name in ("current", "vendor", "datasets"):
        assert (runs / name / "keep").read_bytes() == b"infrastructure"
    with tarfile.open(result["archive"], "r:gz") as packed:
        assert packed.extractfile("runs/old/root/result.json").read() == b'{"unmodified": true}\n'
        assert packed.extractfile("exports/report.txt").read() == b"old report"
        assert packed.getmember("runs/old/root/external").issym()


def test_failed_verification_keeps_originals_in_staging(tmp_path, monkeypatch):
    runs, exports = workspace(tmp_path)
    monkeypatch.setattr(archive, "check_idle", lambda: None)

    def corrupt(*_):
        raise ValueError("digest mismatch")

    monkeypatch.setattr(archive, "verify", corrupt)
    with pytest.raises(ValueError, match="digest mismatch"):
        archive.archive_experiments(runs, exports,
            ["archive", "current", "vendor", "datasets"], execute=True)
    original = next((runs / "archive").glob("*/staging/runs/old/root/result.json"))
    assert original.read_bytes() == b'{"unmodified": true}\n'


def test_credential_like_file_blocks_before_move(tmp_path):
    runs, exports = workspace(tmp_path)
    (runs / "old" / ".env").write_text("sensitive")
    with pytest.raises(ValueError, match="Credential-like"):
        archive.archive_experiments(runs, exports,
            ["archive", "current", "vendor", "datasets"], execute=True)
    assert (runs / "old" / ".env").exists()
    assert not (runs / "archive").exists()


def test_explicit_current_and_output_selection_restores_original_bytes(tmp_path, monkeypatch):
    runs, exports = workspace(tmp_path)
    old = runs / "current" / "completed"
    old.mkdir()
    (old / "summary.json").write_bytes(b'{"completed": true}\n')
    output = tmp_path / "output" / "old-validation"
    output.mkdir(parents=True)
    (output / "ledger.sqlite").write_bytes(b"preserve database bytes")
    # tarfile's data filter removes group-write bits even with umask 0002.
    # Use explicit, distinct file modes that can round-trip through that filter.
    (old / "summary.json").chmod(0o640)
    (output / "ledger.sqlite").chmod(0o600)
    names = ["runs/current/completed", "output/old-validation"]
    before = archive.inventory(tmp_path, [tmp_path / p for p in names], hashes=True)
    plan = archive.archive_experiments(runs, exports, [], selected=names)
    assert plan["selection"] == "explicit" and old.exists() and output.exists()
    monkeypatch.setattr(archive, "check_idle", lambda: None)
    result = archive.archive_experiments(runs, exports, [], selected=names, execute=True)
    assert result["verified"] and result["originals_removed"]
    assert not old.exists() and not output.exists()
    assert (runs / "current" / "keep").read_bytes() == b"infrastructure"
    assert (runs / "old" / "root" / "result.json").exists()
    assert (exports / "report.txt").exists()
    restore = tmp_path / "restored"
    restore.mkdir()
    with tarfile.open(result["archive"]) as packed:
        packed.extractall(restore, filter="data")
    restored = archive.inventory(restore, [restore / p for p in names], hashes=True)
    for name, row in before.items():
        assert {k: v for k, v in restored[name].items() if k != "mtime_ns"} == {
            k: v for k, v in row.items() if k != "mtime_ns"}


@pytest.mark.parametrize("name", ["runs", "runs/current", "runs/vendor/keep", "runs/datasets/keep",
    "runs/archive/old", "output", "src/module.py", "../outside", "/tmp/outside"])
def test_explicit_selection_rejects_protected_or_external_paths(tmp_path, name):
    runs, exports = workspace(tmp_path)
    with pytest.raises(ValueError, match="protected roots"):
        archive.archive_experiments(runs, exports, [], selected=[name], execute=True)
    assert (runs / "old" / "root" / "result.json").exists()
    assert not (runs / "archive").exists()


def test_explicit_selection_rejects_symlink_parents_overlaps_and_missing_inputs(tmp_path):
    runs, exports = workspace(tmp_path)
    (runs / "link").symlink_to(runs / "old", target_is_directory=True)
    for names, error in [(["runs/link/root"], ValueError),
                         (["runs/old", "runs/old/root"], ValueError),
                         (["runs/old", "runs/missing"], FileNotFoundError)]:
        with pytest.raises(error):
            archive.archive_experiments(runs, exports, [], selected=names, execute=True)
    assert (runs / "old" / "root" / "result.json").exists()
    assert not (runs / "archive").exists()


def test_output_credentials_are_rejected_before_move(tmp_path):
    runs, exports = workspace(tmp_path)
    old = tmp_path / "output" / "old"
    old.mkdir(parents=True)
    (old / ".env").write_text("fixture only")
    with pytest.raises(ValueError, match="Credential-like"):
        archive.archive_experiments(runs, exports, [], selected=["output/old"], execute=True)
    assert (old / ".env").exists() and not (runs / "archive").exists()


def test_changed_staging_is_never_removed(tmp_path, monkeypatch):
    runs, exports = workspace(tmp_path)
    monkeypatch.setattr(archive, "check_idle", lambda: None)
    original_pack = archive.pack
    def changed(stage, destination, records):
        original_pack(stage, destination, records)
        (stage / "runs/old/root/result.json").write_bytes(b"changed while packing")
    monkeypatch.setattr(archive, "pack", changed)
    with pytest.raises(ValueError, match="changed while archiving"):
        archive.archive_experiments(runs, exports, [], selected=["runs/old"], execute=True)
    staged = next((runs / "archive").glob("*/staging/runs/old/root/result.json"))
    assert staged.read_bytes() == b"changed while packing"


def test_shell_preview_forwards_explicit_selection(tmp_path):
    workspace(tmp_path)
    old = tmp_path / "output" / "old"
    old.mkdir(parents=True)
    (old / "result.json").write_text("{}")
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    for name in ("archive_experiments.sh", "archive_experiments.py"):
        shutil.copy2(Path(__file__).resolve().parents[2] / "scripts" / name, scripts / name)
    result = subprocess.run(["bash", str(scripts / "archive_experiments.sh"), "plan", "--paths", "output/old"],
        env={**os.environ, "PYTHON": sys.executable}, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["top_level_paths"] == ["output/old"]
    assert old.exists() and not (tmp_path / "runs/archive").exists()


def test_archived_plans_preserve_exposure_and_reject_corrupt_or_reused_names(tmp_path, monkeypatch):
    from rsi_lab.benchmarks.safebench.source_audit import inventory
    from rsi_lab.errors import IntegrityError
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest

    runs, exports = workspace(tmp_path)
    monkeypatch.setattr(archive, "check_idle", lambda: None)
    campaign = runs / "current/pilot"
    plan = {"catalog": [{"benchmark": "agentdojo", "suite": "slack", "task_id": "one"}]}
    save_record(campaign / "plan.json", plan)
    selected = ["runs/current/pilot"]
    with pytest.raises(ValueError, match="unfinished"):
        archive.archive_experiments(runs, exports, [], selected=selected, execute=True)
    save_record(campaign / "run/plan.json", plan)
    hashes = {"plan.json": hashlib.sha256((campaign / "run/plan.json").read_bytes()).hexdigest()}
    save_record(campaign / "run/summary.json", {"plan_sha256": digest(plan), "file_inventory": hashes})
    with pytest.raises(ValueError, match="individual campaign"):
        archive.archive_experiments(runs, exports, [], selected=["runs/current/pilot/run/summary.json"])
    before = inventory(runs / "current", {})
    result = archive.archive_experiments(runs, exports, [], selected=selected, execute=True)
    retained = runs / "current/.exposure" / result["exposure_index"]
    assert result["exposure_plans"] == 2 and not campaign.exists()
    assert {p.name for p in retained.rglob("*") if p.is_file()} == {"plan.json"}
    assert inventory(runs / "current", {}) == before
    with tarfile.open(result["archive"]) as packed:
        packed.extractall(tmp_path, filter="data")
    assert inventory(runs / "current", {}) == before
    again = archive.archive_experiments(runs, exports, [], selected=selected, execute=True)
    assert again["exposure_index"] == result["exposure_index"]
    assert inventory(runs / "current", {}) == before
    save_record(campaign / "plan.json", {"catalog": []})
    with pytest.raises(IntegrityError, match="Conflicting allocation"):
        inventory(runs / "current", {})
    (retained / "pilot/run/plan.json").unlink()
    with pytest.raises(IntegrityError, match="Archived exposure"):
        inventory(runs / "current", {})


@pytest.mark.parametrize("fault", [None, "plan", "manifest", "inventory", "roots", "summary", "protocol"])
def test_fixed_replay_requires_the_complete_manifest_chain(tmp_path, fault):
    from rsi_lab.infra.records import save_record

    runs, exports = workspace(tmp_path)
    replay = runs / "current/replay"
    run = replay / "run"
    plan = {"protocol": "saved-update-confirmation-v1", "roots": [{"root_id": "A"}]}
    manifest = {**plan, "plan_sha256": archive.digest(plan)}
    if fault == "plan":
        manifest["plan_sha256"] = "other"
    if fault == "roots":
        manifest["roots"] = [{"root_id": "B"}]
    if fault == "protocol":
        manifest["protocol"] = "other"
    save_record(replay / "plan.json", plan)
    save_record(run / "plan.json", plan)
    save_record(run / "manifest.json", manifest)
    files = {name: hashlib.sha256((run / name).read_bytes()).hexdigest()
             for name in ("plan.json", "manifest.json")}
    summary = {"protocol": plan["protocol"], "manifest_sha256": archive.digest(manifest),
               "file_inventory": files}
    if fault == "inventory":
        del files["manifest.json"]
    if fault == "manifest":
        summary["manifest_sha256"] = "other"
    if fault == "summary":
        summary["plan_sha256"] = "other"
    save_record(run / "summary.json", summary)
    selected = ["runs/current/replay"]
    if fault:
        with pytest.raises(ValueError, match="manifest|original plan"):
            archive.archive_experiments(runs, exports, [], selected=selected)
    else:
        result = archive.archive_experiments(runs, exports, [], selected=selected)
        assert result["exposure_plans"] == 2
    assert replay.exists() and not (runs / "archive").exists()


def test_changed_frozen_inventory_blocks_archive_before_staging(tmp_path):
    from rsi_lab.infra.records import save_record

    runs, exports = workspace(tmp_path)
    campaign = runs / "current/pilot"
    for folder in (campaign, campaign / "run"):
        save_record(folder / "plan.json", {"catalog": []})
    save_record(campaign / "run/summary.json", {
        "plan_sha256": archive.digest({"catalog": []}), "file_inventory": {"plan.json": "wrong"}})
    with pytest.raises(ValueError, match="Sealed file changed"):
        archive.archive_experiments(runs, exports, [], selected=["runs/current/pilot"], execute=True)
    assert campaign.exists() and not (runs / "archive").exists()


@pytest.mark.parametrize("path", ["runs/current/.exposure", "output/overleaf-paper/data",
                                   "output/pdf", "output/saber-runtime"])
def test_explicit_archive_protects_live_assets(tmp_path, path):
    with pytest.raises(ValueError, match="protected roots"):
        archive.selected_paths(tmp_path, [path])


def test_only_complete_settled_calibration_matrices_can_move(tmp_path, monkeypatch):
    from rsi_lab.infra.records import save_record
    from rsi_lab.serialization import digest
    runs, exports = workspace(tmp_path)
    monkeypatch.setattr(archive, "check_idle", lambda: None)
    name = "runs/current/closed/baseline-deepseek"
    matrix = tmp_path / name
    stage = matrix / "stages/one"
    plan = {"catalog": []}
    save_record(stage / "plan.json", plan)
    save_record(stage / "run/plan.json", plan)
    (stage / "campaign.json").write_text("{}")
    (stage / "config.json").write_text("{}")
    (matrix / "launch.sh").write_text("true")
    archive.write_json(matrix / "settings.json", {"phase": "baseline", "revision": "dev"})

    def hashes(base, *files):
        return {f: hashlib.sha256((base / f).read_bytes()).hexdigest() for f in files}

    save_record(matrix / "matrix.json", {
        "protocol": "safebench-formal-matrix-v2", "mode": "http", "total_roots": 1,
        "files": hashes(matrix, "launch.sh", "settings.json"),
        "coverage": {"safebench": {"cases": {"dev": 12, "probe": 0, "heldout": 0}}},
        "stages": [{"path": "stages/one", "id": "one", "method": "frozen", "roots": 1,
                    "root_ids": ["test"], "frozen_files": hashes(stage, "plan.json", "campaign.json", "config.json")}]})
    with pytest.raises(ValueError, match="Missing calibration"):
        archive.archive_experiments(runs, exports, [], selected=[name])
    save_record(stage / "run/summary.json", {"plan_sha256": digest(plan), "rows": [{"root_id": "test"}],
        "evaluation_scope": "development_training_only", "file_inventory": hashes(stage, "plan.json")})
    db = sqlite3.connect(matrix / "spend.sqlite")
    db.executescript("CREATE TABLE entries(actual INTEGER); INSERT INTO entries VALUES (NULL);")
    with pytest.raises(ValueError, match="Unsettled calibration ledger"):
        archive.archive_experiments(runs, exports, [], selected=[name])
    db.executescript("UPDATE entries SET actual=12;")
    db.close()
    result = archive.archive_experiments(runs, exports, [], selected=[name], execute=True)
    assert result["verified"] and result["exposure_plans"] == 2 and not matrix.exists()
