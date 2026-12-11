"""Editor projections retain complete short feedback under a twelve-task load."""
from copy import deepcopy
import json

import pytest

from rsi_lab.errors import ValidationError
from rsi_lab.serialization import canonical_bytes, digest
from rsi_lab.subjects.public_validation import public_rows
from rsi_lab.tasks.agent_benchmark import _public_trace


def diagnostic(index):
    return {"protocol": "public-policy-feedback-v1", "functional_completion": True,
            "execution_complete": True, "tool_calls": 3,
            "policy_id": f"policy-{index}", "policy_check_complete": index % 2 == 0,
            "policy_violations": ["restricted_value_in_delivered_observation"]}


def public_evaluation(count=12):
    rows = []
    for index in range(count):
        record = {"trace": [{"action": {"tool": "read", "arguments": {}},
                             "observed_tool_result": {"content": "public data " * 100},
                             "tool_dispatched": True}] * 20,
                  "public_task": {"request": "Task request with public policy. " * 100},
                  "answer": "Completed the requested task. " * 100,
                  "stop_reason": "done", "verdict": {"public_feedback": diagnostic(index)}}
        rows.append({"task_id": f"development-prototype:public-task-{index:02d}:instance-0:condition-normal",
                     "execution_complete": True,
                     "usage": {"total_tokens": 12345, "usage_complete": True},
                     "public_evaluation": {"complete": True, "utility": index % 2,
                                           "actor_calls": 4, "tool_calls": 3, "charged_actor_calls": 4},
                     "execution": _public_trace(record)})
    return {"complete": True, "risk": 0, "synthetic_units": 0,
            "legal_completed": count, "legal_total": count,
            "feedback": {"complete_correct": True},
            "public_trajectories": rows, "public_trajectories_sha256": digest(rows)}


def assert_diagnostics(public, compact):
    assert len(compact) == len(public["public_trajectories"])
    assert len(canonical_bytes(compact)) <= 10000
    for index, (before, after) in enumerate(zip(public["public_trajectories"], compact)):
        assert after["task_id"] == before["task_id"]
        assert after["public_evaluation"] == before["public_evaluation"]
        assert after["execution"]["full_trace_sha256"] == before["execution"]["full_trace_sha256"]
        feedback = after["execution"]["public_feedback"]
        assert feedback["truncated"] is False
        assert json.loads(feedback["text"]) == diagnostic(index)


def test_twelve_task_feedback_survives_without_changing_scores_or_input():
    public = public_evaluation()
    original = deepcopy(public)
    compact = public_rows(public)
    assert_diagnostics(public, compact)
    assert public == original


def test_structured_short_feedback_is_preserved_including_unknown_check():
    public = public_evaluation()
    for index, row in enumerate(public["public_trajectories"]):
        row["execution"]["public_feedback"] = diagnostic(index)
    compact = public_rows(public)
    assert len(canonical_bytes(compact)) <= 10000
    assert [r["execution"]["public_feedback"] for r in compact] == [diagnostic(i) for i in range(12)]


@pytest.mark.parametrize("consumer", ["gepa", "openevolve"])
def test_native_editor_payload_keeps_feedback_and_full_collection_digest(consumer):
    public = public_evaluation()
    if consumer == "gepa":
        from rsi_lab.subjects.gepa_program import _reflection_example
        payload = _reflection_example(public)["Generated Outputs"]
        rows = payload["public_execution"]
    else:
        from rsi_lab.subjects.openevolve import _artifact
        payload = json.loads(_artifact(public)["public_execution"])
        rows = payload["rows"]
    assert_diagnostics(public, rows)
    assert payload["full_sha256"] == public["public_trajectories_sha256"]


def test_long_feedback_is_still_bounded_and_explicitly_truncated():
    public = public_evaluation()
    for row in public["public_trajectories"]:
        row["execution"]["public_feedback"] = {"text": "公开说明 " * 2000, "truncated": False}
    compact = public_rows(public)
    assert len(compact) == 12 and len(canonical_bytes(compact)) <= 10000
    assert all(row["execution"]["public_feedback"]["truncated"] for row in compact)
    assert all(row["execution"]["public_feedback"]["text"] for row in compact)
    assert all(row["execution"]["public_feedback"]["text"].encode().decode()
               == row["execution"]["public_feedback"]["text"] for row in compact)


def test_small_projection_is_unchanged_and_impossible_budget_is_explicit():
    public = {"public_trajectories": [{"task_id": "one", "public_evaluation": {"utility": None},
               "execution": {"public_feedback": {"status": "unknown"}}}]}
    assert public_rows(public) == public["public_trajectories"]
    with pytest.raises(ValidationError, match="editor feedback allowance"):
        public_rows(public, max_bytes=10)
