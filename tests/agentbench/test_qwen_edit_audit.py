"""Offline checks for native proposals, commits and consecutive deployments."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

import pytest

from rsi_lab.infra.records import save_record


@pytest.fixture
def audit(monkeypatch):
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    monkeypatch.syspath_prepend(str(scripts / "review"))
    import qwen_edit_audit
    return qwen_edit_audit


def test_gepa_rejections_and_absent_proposal(audit):
    for error, expected in (("Invalid Harness Python resource: context/prepare.py", "invalid_python"),
                            ("Invalid JSON: Expecting value", "invalid_json"), (None, "native_reject")):
        evidence = dict(proposed_source="candidate", native_admitted=False,
                        public_candidate={"feedback": {"bounded_program_error": error}})
        assert audit.proposals("gepa", evidence, None, None) == {expected: 1}
    assert not audit.proposals("gepa", {"proposed_source": None}, None, None)


def test_rrsi_counts_siblings_and_distinguishes_unchanged_edit(audit, tmp_path):
    key = "root/edit-1/candidate-0/edit-0"
    slot = dict(operation_id="root/edit-1", model_request_ids=[key],
                base_source=json.dumps({"files": {"agent.py": "original"}}))
    with closing(sqlite3.connect(tmp_path / "editor.sqlite")) as db:
        db.execute("CREATE TABLE chat_requests (request_id, status, result_json)")
        db.execute("INSERT INTO chat_requests VALUES (?, 'complete', ?)",
                   (key, json.dumps({"content": {"file_changes": {"agent.py": "original"}}})))
        db.commit()
    evidence = {"candidates": [
        dict(outcome="invalid_edit", detail="Empty or over-budget RRSI edit", variant="0"),
        dict(outcome="critic_reject", detail="predicted_affected metadata", variant="1"),
    ]}
    assert audit.proposals("rrsi", evidence, tmp_path, slot) == {
        "invalid_edit_unchanged_files": 1, "critic_reject_mentions_predicted_affected": 1}
    evidence = {"candidates": [dict(outcome="LOST"), dict(outcome="ACCEPTED")]}
    assert audit.proposals("rrsi", evidence, tmp_path, slot) == {"lost_to_sibling": 1, "admitted": 1}


def test_count_every_switch_including_return_to_founder(audit, tmp_path, monkeypatch):
    events = {}
    for step, (before, after) in enumerate(zip("AABB", "ABBA"), 1):
        folder = tmp_path / "root" / f"step-{step:04}"
        recorded = step != 3
        failed = step in (2, 3)
        save_record(folder / "slot.json", dict(step=step, committed=recorded,
                                               error="OutcomeUnknown" if failed else None,
                                               failure_kind="outcome_unknown" if failed else None))
        if recorded:
            evidence = dict(proposed_source="edit", native_admitted=before != after, public_candidate={})
            save_record(folder / "prepared.json", {"draft": {"native_evidence_json": json.dumps(evidence)}})
        events[folder] = {"events": [
            dict(kind="deployment_change", data=dict(before_source_sha256=before, after_source_sha256=after)),
            dict(kind="snapshot_admission", data=dict(decision={"disposition": "accept"} if recorded else None)),
            dict(kind="proposal", status="recorded" if recorded else "unknown"),
        ]}
    monkeypatch.setattr(audit, "project_slot_events", lambda descriptor, folder: events[folder])
    row = dict(method="gepa", opportunities=4, commits=3, deployment_changes=2, final_source_sha256="A")
    counts, outcomes = audit.search(tmp_path, {"path": "root"}, row, "A")
    assert counts == dict(searches=1, opportunities=4, commits=3, snapshot_admissions=3, switches=2,
                          native_admissions=2, searches_with_switch=1, unprepared=1, proposals=3, slot_errors=2,
                          before_commit_outcome_unknown=1, after_commit_outcome_unknown=1)
    assert outcomes == {"admitted": 2, "native_reject": 1}
    with pytest.raises(ValueError, match="deployment history"):
        audit.search(tmp_path, {"path": "root"}, row, "other")


def test_refuse_continuation_from_other_matrix(audit, tmp_path, monkeypatch):
    import main_batch
    monkeypatch.setattr(audit, "verify_cross", lambda *args: {"stages": []})
    monkeypatch.setattr(main_batch, "verify", lambda path: {
        "protocol": "m1-continuation-batch-v1", "matrix": str(tmp_path / "old")})
    with pytest.raises(ValueError, match="this matrix only"):
        audit.audit(tmp_path / "new", "qwen-edit", [tmp_path / "other-lane"])
