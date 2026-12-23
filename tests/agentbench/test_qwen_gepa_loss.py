"""Offline checks of the explicit GEPA loss receipt and fourth-slot boundary."""
from pathlib import Path
import sqlite3

import pytest

from rsi_lab.errors import IntegrityError
from rsi_lab.harness import source
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.review import inventory
from rsi_lab.serialization import digest
from rsi_lab.subjects.gepa_program import initial_snapshot
from scripts import qwen_gepa_loss as recovery


@pytest.fixture
def interrupted(tmp_path):
    root = dict(root_id="gepa-native_only-7", system="gepa", path="roots/gepa-native_only-7", seed=7)
    directory = tmp_path / "run" / root["path"]
    base = initial_snapshot(7, source(), "example", "development only")
    edit = directory.name + "/edit-3"
    third = directory / "step-0003"
    save_record(third / "base.json", base)
    save_record(third / "fatal.json", dict(operation_id=edit, error="UnsupportedCapability",
                                          automatic_retry=False, failure_kind="unexpected_internal_error"))
    save_record(third / "request-baseline.json", {"request_ids": []})
    save_record(directory / "system/proposals" / (digest(edit) + ".plan.json"),
                dict(operation_id=edit, base_sha256=base.sha256, public_plan_sha256="plan"))
    for i in range(9):
        case = dict(case_id=f"case-{i}", partition="dev")
        request = "gepa.program.public." + digest({"operation": edit, "index": i})
        subset = third / "public/subsets" / digest([case["case_id"]])
        save_record(subset / "subset.json", dict(case_ids=[case["case_id"]], parent_plan_sha256="plan"))
        save_record(subset / digest(request) / "request.json", dict(operation_id=request, candidate=base))
        if i < 8:
            save_record(subset / digest(request) / "evaluation.json", {})
    operation = request + "/case/0/task/" + digest(case["case_id"])[:16]
    identity = dict(operation_id=operation, case_sha256=digest(case), source_sha256=digest(source()), backend={})
    episode = directory / "train-episodes" / digest(operation)
    save_record(episode / "intent.json", identity)
    save_record(episode / "fatal.json", dict(identity=identity, trace=[], effects=[], error_type="UnsupportedCapability"))
    with sqlite3.connect(episode.parent / "episodes.sqlite") as db:
        db.execute("CREATE TABLE episodes (operation_id, identity_sha256)")
        db.execute("INSERT INTO episodes VALUES (?, ?)", (operation, digest(identity)))
    for name in ("editor.sqlite", "train.sqlite"):
        with sqlite3.connect(directory / name) as db:
            db.execute("CREATE TABLE chat_requests (request_id)")
    return directory, root, base, {"catalog": [case], "benchmark": {}}


def test_reconcile_missing_preserves_the_snapshot_and_both_fatal_records(interrupted):
    directory, root, base, plan = interrupted
    before = inventory(directory)
    receipt = recovery._loss(directory, plan, base)
    assert inventory(directory) == before
    for _ in range(2):
        recovery._append_missing(directory, root, base, receipt, {}, 43.0)
    after = inventory(directory)
    assert {k: after[k] for k in before} == before
    third = directory / "step-0003"
    slot = read_record(third / "slot.json")
    assert slot["status"] == "missing" and slot["public_active"] is None
    assert not slot["committed"] and not slot["model_request_ids"] and not slot["candidate_sources"]
    assert read_record(third / "active.json") == read_record(third / "base.json")
    assert read_record(third / "missing.json")["automatic_retry"] is False
    assert receipt["slot_fatal_sha256"] == digest(read_record(third / "fatal.json"))
    assert receipt["episode_fatal_sha256"] == digest(read_record(next(directory.glob("train-episodes/*/fatal.json"))))


@pytest.mark.parametrize("change", ["dispatch", "editor", "extra", "reservation"])
def test_rejects_evidence_of_work_or_loss_of_reservation(interrupted, change):
    directory, root, base, plan = interrupted
    receipt = recovery._loss(directory, plan, base)
    if change == "extra":
        save_record(next(directory.glob("train-episodes/*/fatal.json")).parent / "result.json", {})
    elif change == "reservation":
        with sqlite3.connect(directory / "train-episodes/episodes.sqlite") as db:
            db.execute("UPDATE episodes SET identity_sha256='other'")
    else:
        if change == "dispatch":
            db_path = directory / "train.sqlite"
            request = "actor-" + receipt["identity_sha256"] + "-0001"
        else:
            db_path = directory / "editor.sqlite"
            request = "gepa.program.reflect." + digest({"operation": receipt["operation_id"], "base": base.sha256})
        with sqlite3.connect(db_path) as db:
            db.execute("INSERT INTO chat_requests VALUES (?)", (request,))
    with pytest.raises(IntegrityError):
        recovery._loss(directory, plan, base)


def test_aggregation_retains_the_full_prefix_and_never_scores(interrupted):
    directory, root, base, plan = interrupted
    receipt = recovery._loss(directory, plan, base)
    resources = dict(train={"dispatched_calls": 417}, editor={"dispatched_calls": 2}, probe=None)
    recovery._append_missing(directory, root, base, receipt, resources, 43)
    save_record(directory / "baseline-outcome.json", {"public": {"score": 0.5}})
    save_record(directory / "baseline-resources.json", {})
    save_record(directory / "step-0001/base.json", base)
    save_record(directory / "step-0004/active.json", base)
    for i in (1, 2, 4):
        save_record(directory / f"step-{i:04d}/slot.json", dict(step=i, public_active={"score": 1},
                    status="complete", committed=True, base_source=source(), active_source=source(),
                    resources=resources))
    value = recovery._aggregate(directory, root)
    assert [point["step"] for point in value["learning_curve"]] == list(range(5))
    assert value["learning_curve"][3]["status"] == "missing"
    assert value["learning_curve"][3]["public"] is None
    assert value["editor_usage"] == resources["editor"]
    assert not (directory / "test.sqlite").exists()
    assert not (directory.parents[1] / "generation_complete.json").exists()


def test_wrong_stage_cannot_dispatch_or_create_a_run(tmp_path):
    with pytest.raises(IntegrityError, match="campaign"):
        recovery.reconcile(Path(tmp_path), apply=True)
    assert not list(tmp_path.iterdir())


def test_saved_fourth_slot_is_never_dispatched_again(interrupted, monkeypatch):
    """The operator stops at generation, even on repeated explicit invocations."""
    directory, root, base, plan = interrupted
    output, stage = directory.parents[1], directory.parents[2]
    manifest = {"roots": [root], "config": {"mode": "scripted", "training": {}}}
    plan["execution"] = {"root_workers": 1, "max_in_flight": 1, "requests_per_minute": 60, "cooldown_seconds": 0}
    receipt = recovery._loss(directory, plan, base)
    resources = dict(train={}, editor={}, probe=None)
    save_record(directory / "step-0001/base.json", base)
    save_record(directory / "baseline-outcome.json", {"public": None})
    save_record(directory / "baseline-resources.json", {})

    def complete(i):
        save_record(directory / f"step-{i:04d}/slot.json", dict(step=i, public_active=None,
                    status="complete", committed=False, base_source=source(), active_source=source(),
                    resources=resources))

    complete(1)
    complete(2)
    calls = []

    def advance(run, descriptor, saved, backend, loss):
        assert run == output and descriptor == root and saved == manifest and loss == receipt
        calls.append(4)
        recovery._append_missing(directory, root, base, loss, resources, 43)
        complete(4)
        save_record(directory / "step-0004/active.json", base)

    # Isolate scheduling from the private campaign pins. No HTTP factory is reached.
    monkeypatch.setattr(recovery, "ORIGINAL", stage)
    monkeypatch.setattr(recovery.execution, "__file__", str(stage / "execution-source/package/execution.py"))
    monkeypatch.setattr(recovery, "_inputs", lambda *_: (plan, manifest))
    monkeypatch.setattr(recovery, "_verify", lambda *_: receipt)
    monkeypatch.setattr(recovery.study, "validate_config", lambda cfg: cfg)
    monkeypatch.setattr(recovery.study, "_prepare", lambda *_: (None, plan))
    monkeypatch.setattr(recovery, "_advance", advance)
    assert recovery.reconcile(stage) == receipt
    assert calls == [] and not (directory / "root.json").exists()
    assert recovery.reconcile(stage, apply=True) == receipt
    saved = inventory(directory)
    assert recovery.reconcile(stage, apply=True) == receipt
    assert calls == [4] and inventory(directory) == saved
    assert not (output / "generation_complete.json").exists()
