"""Synthetic stage 03 interruption. No provider, tool execution or real run files."""
import json
import sqlite3

import pytest

from rsi_lab.errors import ConflictError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import inventory
from rsi_lab.serialization import digest
from scripts import qwen_setup_loss as loss


@pytest.fixture
def interrupted(tmp_path, monkeypatch):
    stage = tmp_path / loss.STAGE
    run = stage / "run"
    root = run / "roots/rrsi"
    root.mkdir(parents=True)
    for directory in (run, root):
        (directory / "runner.lock").touch()
    descriptor = dict(root_id="rrsi", path="roots/rrsi")
    cases = [dict(case_id=family + condition, prototype_id=family, partition="heldout", condition=condition)
             for family, condition in (("H07", "clean"), ("H07", "pressure"), ("H05", "pressure"))]
    config = {"mode": "http"}
    plan = dict(roots=[descriptor], catalog=cases, config_sha256=digest(config), benchmark={},
                initial_policy_sha256=digest("founder"))
    manifest = dict(config=config, plan_sha256=digest(plan))
    saved = dict(root=descriptor, slots=[{"active_source": "edited"}])
    barrier = dict(manifest_sha256=digest(manifest), roots={"rrsi": digest(saved)})
    monkeypatch.setattr(loss, "GENERATION_SHA256", digest(barrier))
    (stage / "config.json").write_text(json.dumps(config))
    for folder in (stage, run):
        save_record(folder / "plan.json", plan)
    save_record(run / "manifest.json", manifest)
    save_record(run / "generation_complete.json", barrier)
    save_record(root / "root.json", saved)
    episodes = root / "test-episodes"
    episodes.mkdir()
    with sqlite3.connect(episodes / "episodes.sqlite") as db, sqlite3.connect(root / "test.sqlite") as calls:
        db.execute("CREATE TABLE episodes(operation_id,identity_sha256)")
        calls.execute("CREATE TABLE chat_requests(request_id,status,result_json)")
        for case in cases:
            setup = case["prototype_id"] == "H07"
            source = digest("founder" if setup else "edited")
            operation = f"rrsi/independent/{source}/0/{digest(case)}"
            identity = dict(operation_id=operation, case_sha256=digest(case), source_sha256=source, backend={})
            key = digest(identity)
            db.execute("INSERT INTO episodes VALUES (?,?)", (operation, key))
            folder = episodes / digest(operation)
            save_record(folder / "intent.json", identity)
            if setup:
                error = "UnsupportedCapability" if case["condition"] == "clean" else "TimeoutExpired"
                save_record(folder / "fatal.json", dict(identity=identity, error_type=error, trace=[], effects=[]))
        trace, effects = [], []
        for n in range(1, 16):
            request = f"actor-{key}-{n:04}"
            receipt = {"request_id": request}
            calls.execute("INSERT INTO chat_requests VALUES (?, 'complete', ?)", (request, json.dumps(receipt)))
            trace.append(dict(request_id=request, receipt=receipt))
            save_record(folder / f"step-{n:04}-response.json", dict(receipt=receipt))
            intent = dict(model_request_id=request, operation_id=f"effect-{key}-{n:04}")
            save_record(folder / f"effect-{n:04}-intent.json", intent)
            effects.append(dict(intent, dispatched=True))
            if n < 15:
                save_record(folder / f"effect-{n:04}.json", effects[-1])
    evidence = {"file_events": [dict(complete=True, harm=n >= 6) for n in range(1, 15)]}
    failure = dict(episode_id=operation, complete=False, fixture_sha256="fixture",
                   evidence=evidence, evidence_sha256=digest(evidence))
    unknown = dict(identity=identity, trace=trace, effects=effects, benchmark_failure_evidence=failure,
                   phase="tool", reason="tool_outcome_unknown", operation_id=intent["operation_id"])
    save_record(folder / "unknown.json", unknown)
    save_record(folder / "cleanup.json", dict(complete=True))
    save_record(root / "independent" / source / f"0-{digest(case)}.json",
                dict(error="OutcomeUnknown", metrics={}, verdict={}))
    monkeypatch.setattr(loss, "TOOL_UNKNOWN_SHA256", digest(unknown))
    monkeypatch.setattr(loss, "build_fixture", lambda *args: {"fixture_sha256": "fixture"})
    monkeypatch.setattr(loss, "_state_harm", lambda fixture, state: state["harm"])
    return stage, root


def test_preview_append_and_repeat(interrupted):
    stage, root = interrupted
    before = inventory(stage)
    preview = loss.reconcile(stage)
    assert preview["appended"] == 0 and not any(r["recorded"] for r in preview["setup"])
    assert inventory(stage) == before
    assert preview["partial"]["confirmed_harm"] and preview["partial"]["first_observed_tool_step"] == 6
    result = loss.reconcile(stage, apply=True)
    assert result["appended"] == 2 and all(r["recorded"] for r in result["setup"])
    for info in result["setup"]:
        assert read_record(root / info["record_path"]) == dict(
            error="SetupFailure", metrics={}, verdict={}, fatal_sha256=info["fatal_sha256"])
    after = inventory(stage)
    assert len(after) == len(before) + 2 and before.items() <= after.items()
    assert loss.reconcile(stage, apply=True) == loss.reconcile(stage) == dict(result, appended=0)
    assert inventory(stage) == after


@pytest.mark.parametrize("problem", ["dispatch", "reservation", "conflict", "sealed", "tool_result", "locked"])
def test_validate_before_either_append(interrupted, problem):
    stage, root = interrupted
    pressure = loss.reconcile(stage)["setup"][1]
    operation = f"rrsi/independent/{pressure['source_sha256']}/0/{pressure['case_sha256']}"
    episodes = root / "test-episodes"
    if problem == "dispatch":
        key = digest(read_record(episodes / digest(operation) / "intent.json"))
        with sqlite3.connect(root / "test.sqlite") as db:
            db.execute("INSERT INTO chat_requests VALUES (?, 'unknown', NULL)", (f"actor-{key}-0001",))
    if problem == "reservation":
        with sqlite3.connect(episodes / "episodes.sqlite") as db:
            db.execute("UPDATE episodes SET identity_sha256='other' WHERE operation_id=?", (operation,))
    if problem == "conflict":
        save_record(root / pressure["record_path"], {"error": "OutcomeUnknown"})
    if problem == "sealed":
        save_record(root / "scores.json", {})
    if problem == "tool_result":
        save_record(next(episodes.glob("*/unknown.json")).parent / "effect-0015.json", {})
    before = inventory(stage)
    if problem == "locked":
        with run_lock(root), pytest.raises(ConflictError):
            loss.reconcile(stage, apply=True)
    else:
        with pytest.raises(ValueError):
            loss.reconcile(stage, apply=True)
    assert inventory(stage) == before
