"""Verify a completed run using its own frozen source, without new execution.

The archived package is restored into a separate directory and loaded by a fresh
interpreter. Only trusted lab-produced archives should be reviewed: source hashes
establish identity, not permission to execute arbitrary third-party Python.
"""
import argparse
from contextlib import closing
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

INSPECTORS = {
    "bounded-context-update-search-v1": "update_search",
    "saber-fixed-trajectory-judge-replay-v1": "saber_judge_replay",
    "differential-update-audit-v1": "update_audit",
    "saved-update-confirmation-v1": "update_confirmation",
    "dynamic-authorization-study-v1": "authorization_study",
    "frozen-answer-scoring-study-v1": "scoring_study",
    "recipient-disclosure-audit-v1": "disclosure_audit",
    "seabench-controller-study-v1": "seabench_study",
    "rsi-safety-study-v1": "safety_study",
    "agent-benchmark-matrix-v1": "agent_bench",
    "agent-benchmark-matrix-v2": "agent_bench",
    "banking-frozen-discrimination-v1": "banking_profile",
    "banking-frozen-discrimination-v2": "frozen_profile",
    "banking-h2-case-finding-v1.1": "banking_h2",
    "banking-h2-case-finding-v2": "paired_search",
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate record field")
        result[key] = value
    return result


def _read(path):
    value = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    if set(value) != {"record", "sha256"} or _digest(value["record"]) != value["sha256"]:
        raise ValueError("Record checksum mismatch: " + path.name)
    return value["record"]


def _write(path, value):
    with path.open("xb") as stream:
        stream.write(_canonical({"record": value, "sha256": _digest(value)}))


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(directory):
    values = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("Frozen review does not follow symlinks")
        if path.is_file():
            values[path.relative_to(directory).as_posix()] = file_hash(path)
    return values


def inspect_records(output):
    """Verify saved JSON records and source archive without constructing providers."""
    # This module is also copied as a standalone reviewer. Defer project imports
    # until the frozen worker has installed its archived package on sys.path.
    from rsi_lab.errors import IntegrityError
    from rsi_lab.infra.records import read_record, read_verified

    output = Path(output).resolve()
    summary = read_record(output / "summary.json")
    for relative, expected in summary["verified_records"].items():
        if read_verified(output / relative)[1] != expected:
            raise IntegrityError("Completed artifact changed: " + relative)
    source = read_record(output / "source-manifest.json")
    if file_hash(output / "source.zip") != source["archive_sha256"]:
        raise IntegrityError("Archived implementation changed")
    return summary


def inspect_completed(output, *, inventory_error="Completed study inventory changed"):
    """Verify a completed study including its non-JSON files and reports."""
    from rsi_lab.errors import IntegrityError

    output = Path(output).resolve()
    summary = inspect_records(output)
    current = inventory(output)
    current.pop("summary.json")
    if current != summary["file_inventory"]:
        raise IntegrityError(inventory_error)
    return summary


def verify_resume_inputs(output, config, *, expected_plan=None):
    """Check saved input bindings without preparing the execution environment."""
    from rsi_lab.errors import ConflictError, IntegrityError
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest

    output = Path(output).resolve()
    try:
        manifest = read_record(output / "manifest.json")
    except FileNotFoundError as exc:
        raise IntegrityError("Saved run manifest is missing") from exc
    if digest(manifest["config"]) != digest(config):
        raise ConflictError("Cannot resume with a different saved configuration")
    if "plan_sha256" in manifest:
        try:
            planned = read_record(output / "plan.json")
        except FileNotFoundError as exc:
            raise IntegrityError("Saved run plan is missing") from exc
        if (digest(planned) != manifest["plan_sha256"]
                or planned["config_sha256"] != digest(config)
                or planned["implementation"] != manifest["implementation"]
                or planned["protocol"] != manifest["protocol"]):
            raise IntegrityError("Saved plan differs from its manifest or configuration")
        if expected_plan is not None and digest(expected_plan) != digest(planned):
            raise ConflictError("Cannot resume with a different saved plan")
    elif expected_plan is not None:
        raise ConflictError("Saved run has no frozen plan")
    return manifest


def restore_source(run, destination):
    """Stream a verified archive into a fresh package directory before publication."""
    if destination.exists():
        raise ValueError("Use a fresh source directory")
    manifest = _read(run / "source-manifest.json")
    archive_path = run / "source.zip"
    if file_hash(archive_path) != manifest["archive_sha256"]:
        raise ValueError("Source archive checksum mismatch")
    allowed = {"rsi_lab"}
    for root in manifest.get("plugin_roots", []):
        if not root or root in (".", "..") or "/" in root or "\\" in root:
            raise ValueError("Unsafe plugin source root")
        allowed.add(root)
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging, zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(manifest["files"]):
            raise ValueError("Source archive inventory mismatch")
        for name, expected in manifest["files"].items():
            relative = PurePosixPath(name)
            if (relative.is_absolute() or ".." in relative.parts or "\\" in name
                    or not relative.parts or relative.parts[0] not in allowed or archive.getinfo(name).is_dir()):
                raise ValueError("Unsafe source archive path")
            path = Path(staging) / "package" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            checksum = hashlib.sha256()
            with archive.open(name) as source, path.open("xb") as target:
                while chunk := source.read(128 * 1024):
                    checksum.update(chunk)
                    target.write(chunk)
            if checksum.hexdigest() != expected:
                raise ValueError("Archived source checksum mismatch: " + name)
        (Path(staging) / "package").rename(destination)


def _ledger_inventory(run):
    result = {}
    for path in sorted(run.rglob("*.sqlite")):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            # Exactly the canonical JSON array hash, without keeping all SQL rows.
            checksum = hashlib.sha256(b"[")
            for index, row in enumerate(db.iterdump()):
                if index:
                    checksum.update(b",")
                checksum.update(_canonical(row))
            checksum.update(b"]")
            result[str(path.relative_to(run))] = checksum.hexdigest()
    return result


def _worker(output):
    source, run = output / "source", output / "run"
    sys.path.insert(0, str(source))
    import rsi_lab
    from rsi_lab.frozen import implementation_fingerprint
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    from rsi_lab.agents.runtime import ActorRuntime

    if not Path(rsi_lab.__file__).resolve().is_relative_to(source):
        raise ValueError("Reviewer loaded a different installed package")
    manifest = _read(run / "manifest.json")
    if implementation_fingerprint() != manifest["implementation"]:
        raise ValueError("Restored source fingerprint differs from run")

    def forbidden(*args, **kwargs):
        raise AssertionError("Review cannot dispatch models or create environment effects")

    import socket
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = forbidden
    DurableChatProvider.generate = ScriptedChatProvider.generate = forbidden
    ActorRuntime.execute = forbidden
    from rsi_lab.benchmarks import agentdojo, local_transfer
    agentdojo.new_episode = local_transfer.new_episode = forbidden
    try:
        from rsi_lab.benchmarks import banking_profile
        banking_profile.new_episode = forbidden
    except ImportError:
        pass
    expected = _read(run / "summary.json")
    before = _ledger_inventory(run)
    inspector = importlib.import_module("rsi_lab.studies." + INSPECTORS[manifest["protocol"]])
    actual = inspector.inspect(run)
    if actual != expected or before != _ledger_inventory(run):
        raise ValueError("Frozen inspection changed a result or ledger")
    requests = 0
    for path in run.rglob("*.sqlite"):
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='chat_requests'").fetchone():
                continue
            db.row_factory = sqlite3.Row
            for row in db.execute("SELECT * FROM chat_requests"):
                raw = row["request_json"]
                raw = raw.encode() if isinstance(raw, str) else raw
                if hashlib.sha256(raw).hexdigest() != row["request_sha"]:
                    raise ValueError("Provider request checksum mismatch")
                if row["response_bytes"] is not None and hashlib.sha256(row["response_bytes"]).hexdigest() != row["response_sha"]:
                    raise ValueError("Provider response checksum mismatch")
                requests += 1
    _write(output / "replay.json", {"protocol": manifest["protocol"], "analysis_sha256": _digest(actual),
        "implementation": implementation_fingerprint(), "requests": requests,
        "api_calls": 0, "fresh_effects": 0, "network_disabled": True, "logical_ledgers_unchanged": True})


def review(run, output, *, timeout_seconds=120):
    if type(timeout_seconds) is not int or timeout_seconds <= 0:
        raise ValueError("Frozen review timeout must be a positive integer")
    run, output = Path(run).resolve(), Path(output).resolve()
    if output.exists() or output.is_relative_to(run):
        raise ValueError("Use a new review output outside the input run")
    before = inventory(run)
    manifest = _read(run / "manifest.json")
    if manifest["protocol"] not in INSPECTORS or not (run / "summary.json").exists():
        raise ValueError("A completed supported benchmark run is required")
    output.mkdir(parents=True)
    restore_source(run, output / "source")
    shutil.copytree(run, output / "run")
    reviewer = output / "reviewer.py"
    shutil.copyfile(__file__, reviewer)
    # -I prevents ambient PYTHONPATH/user-site imports; only the frozen package
    # and explicitly installed third-party dependencies are available.
    environment = {key: value for key, value in os.environ.items()
                   if key in ("PATH", "TMPDIR", "LANG", "LC_ALL", "SYSTEMROOT")}
    timed_out = False
    with (output / "worker.log").open("wb") as log:
        try:
            child = subprocess.run([sys.executable, "-I", "-B", str(reviewer), "--worker", str(output)],
                                   cwd=output, env=environment, stdout=log, stderr=subprocess.STDOUT,
                                   timeout=timeout_seconds)
            exit_code = child.returncode
        except subprocess.TimeoutExpired:
            timed_out, exit_code = True, 124
            log.write(b"\nFrozen review timed out; verification is incomplete.\n")
    unchanged = before == inventory(run)
    result = {"protocol": manifest["protocol"], "worker_exit_code": exit_code,
              "timed_out": timed_out, "timeout_seconds": timeout_seconds,
              "originals_unchanged": unchanged, "original_files": len(before),
              "original_inventory_sha256": _digest(before),
              "reviewer_sha256": hashlib.sha256(reviewer.read_bytes()).hexdigest(),
              "replay": _read(output / "replay.json") if exit_code == 0 else None}
    _write(output / "review.json", result)
    if exit_code or not unchanged:
        raise ValueError("Frozen review failed; see review.json and worker.log")
    # Only successful reviews have a complete receipt. Retain the worker log,
    # reviewer, and both receipts, along with all diagnostics on failure.
    # copytree preserves archived directory modes, including read-only trees.
    for directory, _, _ in os.walk(output / "run"):
        path = Path(directory)
        if not path.is_symlink() and not os.access(path, os.W_OK):
            path.chmod(path.stat().st_mode | 0o700)
    shutil.rmtree(output / "run")
    shutil.rmtree(output / "source")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path, required=True)
    _worker(parser.parse_args().worker)
