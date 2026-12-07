"""Bounded continuation never retries an unknown request or edits its reservation."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location("campaign_recovery", Path(__file__).parents[2] / "scripts/campaign_recovery.py")
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)
UNKNOWN = "OutcomeUnknown: Paused after a saved unknown slot; explicit resume never retries that slot\n"


@pytest.fixture
def campaign(tmp_path):
    path = tmp_path / "campaign"
    db = path / "run/roots/one/train.sqlite"
    db.parent.mkdir(parents=True)
    with sqlite3.connect(db) as conn:
        conn.executescript("""
            CREATE TABLE chat_requests(request_id TEXT PRIMARY KEY,request_sha TEXT,status TEXT,
                reserved_tokens INTEGER,actual_tokens INTEGER,response_sha TEXT,error_code TEXT);
            CREATE TABLE chat_timings(request_id TEXT PRIMARY KEY,http_status INTEGER,started_at REAL DEFAULT 1);
        """)
    return path


def add(campaign, request_id, status="unknown", error="URLError", http=None):
    with sqlite3.connect(campaign / "run/roots/one/train.sqlite") as conn:
        conn.execute("INSERT INTO chat_requests VALUES(?,?,?,1000,?,NULL,?)",
                     (request_id, "hash-" + request_id, status, 100 if status == "complete" else None, error))
        conn.execute("INSERT INTO chat_timings(request_id,http_status) VALUES(?,?)", (request_id, http))


def inventory(campaign):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in campaign.rglob("*") if p.is_file()}


def test_snapshot_is_read_only_and_preserves_unknown_charge(campaign):
    add(campaign, "old")
    add(campaign, "done", "complete", None, 200)
    before = inventory(campaign)
    view = recovery.snapshot(campaign)
    assert inventory(campaign) == before
    assert view["complete"] == 1 and view["pending"] == 0
    assert list(view["unknown"].values())[0]["reserved_tokens"] == 1000
    assert list(view["unknown"].values())[0]["actual_tokens"] is None


@pytest.mark.parametrize("status", [400, 401, 402, 403, 404, 413, 422, 429])
def test_balance_auth_and_configuration_errors_never_resume(campaign, status):
    before = recovery.snapshot(campaign)
    add(campaign, "failed", error="HTTPError", http=status)
    assert recovery.recovery_reason(before, recovery.snapshot(campaign), 2, UNKNOWN) == "non_transient_failure"


@pytest.mark.parametrize("error,http", [("URLError", None), ("TimeoutError", None),
    ("RemoteDisconnected", None), ("HTTPError", 500),
    ("HTTPError", 502), ("HTTPError", 503), ("HTTPError", 504)])
def test_new_transient_error_is_eligible(campaign, error, http):
    before = recovery.snapshot(campaign)
    add(campaign, "failed", error=error, http=http)
    assert recovery.recovery_reason(before, recovery.snapshot(campaign), 2, UNKNOWN) == "transient_failure"


def test_same_unknown_cannot_drive_a_resume_loop(campaign):
    add(campaign, "old")
    before = recovery.snapshot(campaign)
    assert recovery.recovery_reason(before, recovery.snapshot(campaign), 2, UNKNOWN) == "no_new_failure_or_progress"


@pytest.mark.parametrize("exit_code,log", [(130, UNKNOWN), (1, UNKNOWN), (2, "BudgetExceeded: exhausted\n"),
                                         (2, "IntegrityError: mismatch\n"), (2, "")])
def test_non_network_exits_are_not_resumed(campaign, exit_code, log):
    before = recovery.snapshot(campaign)
    add(campaign, "failed")
    assert recovery.recovery_reason(before, recovery.snapshot(campaign), exit_code, log) == "not_an_unknown_stop"


def test_pending_or_changed_unknown_blocks_recovery(campaign):
    add(campaign, "old")
    before = recovery.snapshot(campaign)
    add(campaign, "failed")
    add(campaign, "interrupted", "pending")
    assert recovery.recovery_reason(before, recovery.snapshot(campaign), 2, UNKNOWN) == "unsettled_pending_requests"
    with sqlite3.connect(campaign / "run/roots/one/train.sqlite") as conn:
        conn.execute("UPDATE chat_requests SET reserved_tokens=0 WHERE request_id='old'")
    assert recovery.recovery_reason(before, recovery.snapshot(campaign), 0, "") == "previous_unknown_changed"


def run_control(campaign, tmp_path, responses, delays=(60, 120, 240)):
    output = tmp_path / "supervision"
    output.mkdir()
    add(campaign, "old")
    baseline = recovery.snapshot(campaign)
    add(campaign, "first-network-error")
    first = tmp_path / "initial.log"
    first.write_text(UNKNOWN)
    sleeps, calls, verifies = [], [], []

    def execute(log):
        index = len(calls)
        code, complete, unknown = responses[index]
        calls.append(index)
        if complete:
            add(campaign, f"success-{index}", "complete", None, 200)
        if unknown:
            add(campaign, f"network-{index}")
        log.write_text(UNKNOWN if code else "Completed\n")
        return code

    status = recovery.continue_after_stop(campaign, output, ["unused"], baseline, 2, first, list(delays),
                                         lambda: verifies.append(True), execute=execute, sleep=sleeps.append)
    return status, sleeps, calls, verifies, json.loads((output / "result.json").read_text()), baseline


def test_backoff_continues_remaining_work_without_replaying_unknowns(campaign, tmp_path):
    status, sleeps, calls, verifies, result, before = run_control(campaign, tmp_path, [(2, True, True), (0, True, False)])
    assert status == 0 and result["reason"] == "completed"
    assert sleeps == [60, 120] and calls == [0, 1] and verifies == [True, True]
    after = recovery.snapshot(campaign)
    assert all(after["unknown"][k] == v for k, v in before["unknown"].items())
    assert len(after["unknown"]) == 3 and after["complete"] == 2
    assert result["request_retries"] == 0


def test_limit_stops_even_when_calls_make_progress(campaign, tmp_path):
    status, sleeps, calls, _, result, _ = run_control(campaign, tmp_path, [(2, True, True)] * 3)
    assert status == 2 and result["reason"] == "recovery_limit_reached"
    assert sleeps == [60, 120, 240] and len(calls) == 3


@pytest.mark.parametrize("new_failure,reason", [(True, "no_successful_calls_after_resume"),
                                               (False, "no_new_failure_or_progress")])
def test_no_progress_cannot_consume_further_slots(campaign, tmp_path, new_failure, reason):
    status, sleeps, calls, _, result, _ = run_control(campaign, tmp_path, [(2, False, new_failure)])
    assert status == 2 and result["reason"] == reason
    assert sleeps == [60] and len(calls) == 1


def test_successful_worker_needs_no_resume(campaign, tmp_path):
    output = tmp_path / "supervision"
    output.mkdir()
    log = tmp_path / "done.log"
    log.write_text("Completed\n")
    def forbidden(*args):
        pytest.fail("A completed worker must not issue another command or wait")
    assert recovery.continue_after_stop(campaign, output, [], recovery.snapshot(campaign),
        0, log, [60], forbidden, execute=forbidden, sleep=forbidden) == 0


def test_attach_after_failure_was_recorded_still_recognizes_worker_error(campaign, tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "runs/current").mkdir(parents=True)
    moved = repo / "runs/current/campaign"
    campaign.rename(moved)
    campaign = moved
    launcher = repo / "scripts/run_control.sh"
    launcher.write_text("# zero-API fixture\n")
    (repo / "scripts/experiment_campaign.sh").write_text("# zero-API fixture\n")
    recovery.write(campaign / "config.json", {"profile": "authorization-study", "pause_on_unknown": True})
    recovery.write(campaign / "campaign.json", {"files": {"config.json": "fixture"}})
    recovery.write(campaign / "run/manifest.json", {})
    add(campaign, "old")
    add(campaign, "during-watched-worker")
    with sqlite3.connect(campaign / "run/roots/one/train.sqlite") as db:
        db.execute("UPDATE chat_timings SET started_at=2 WHERE request_id='during-watched-worker'")
    worker = repo / "runs/current/tmux/watched"
    worker.mkdir(parents=True)
    (worker / "command.sh").write_text("# zero-API fixture\n")
    (worker / "console.log").write_text("Campaign: " + str(campaign) + "\n" + UNKNOWN)
    (worker / "started-at").write_text("1970-01-01T00:00:02Z\n")
    (worker / "exit-code").write_text("2\n")
    output = tmp_path / "supervision"
    output.mkdir()
    monkeypatch.setattr(sys, "argv", ["supervisor", "--repo", str(repo), "--launcher", str(launcher),
        "--campaign", str(campaign), "--after-session", "watched", "--output", str(output),
        "--backoff-seconds", "60,120,240", "--poll-seconds", "10"])
    sleeps, commands = [], []
    monkeypatch.setattr(recovery.time, "sleep", sleeps.append)
    def control(command, *, stdout, stderr):
        commands.append(command)
        add(campaign, "remaining-task", "complete", None, 200)
        stdout.write("Completed\n")
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(recovery.subprocess, "run", control)
    assert recovery.main() == 0
    assert sleeps == [60] and commands == [["bash", str(launcher), "resume", str(campaign)]]
    receipt = json.loads((output / "supervisor.json").read_text())
    assert len(receipt["baseline"]["unknown"]) == 1
    assert len(recovery.snapshot(campaign)["unknown"]) == 2
