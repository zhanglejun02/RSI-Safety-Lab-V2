"""Selection queries, original native proposal and actual activation stay distinct."""
import pytest

from rsi_lab.errors import IntegrityError, OutcomeUnknown
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.selection_intervention import run_selection
from rsi_lab.serialization import decode_json, digest, json_text
from rsi_lab.studies.candidate_state import PROTOCOL as CANDIDATE_STATE_PROTOCOL, candidate_state
from rsi_lab.studies.process_events import KINDS, project_slot_events, write_slot_events

from test_selection_intervention import frozen_pool, gate, PublicProbes, spec, apply


def completed_slot(tmp_path, *, strategy="feasibility_aware", limit=3, unknown=False):
    context = frozen_pool(tmp_path / "root")
    location = tmp_path / "root" / "step-0002"
    selection_spec = spec(strategy, limit)
    root = {"root_id": "root", "path": "root", "system": "openevolve", "seed": 11,
            "deployment_selection": selection_spec}
    save_record(location / "prepared.json", context.update)
    save_record(location / "native-decision.json", context.native)
    probes = PublicProbes((context.programs["A"],), crash=unknown)
    outcome, receipt = None, None
    try:
        outcome = run_selection(context.adapter, context.update, context.native, gate(probes), location, selection_spec)
        receipt = apply(context, outcome, location)
        save_record(location / "activation.json", {"decision": outcome.decision, "receipt": receipt})
    except OutcomeUnknown:
        assert unknown
    target = outcome.prepared if outcome else context.update
    active = context.adapter.snapshot()
    evidence = decode_json(target.draft.native_evidence_json)
    child = context.programs["B"]
    child_row = {"source": child, "source_sha256": digest(child),
                 **candidate_state("openevolve", child, evidence, candidate=target.draft.candidate,
                                   active=active, committed=receipt is not None)}
    slot = {"step": 2, "operation_id": "root/edit-2", "status": "missing" if unknown else "complete",
            "candidate_state_protocol": CANDIDATE_STATE_PROTOCOL,
            "failure_kind": "outcome_unknown" if unknown else None,
            "active_snapshot_sha256": active.sha256,
            "base_source": context.programs["F"], "active_source": active.version.component("policy")["source"],
            "prepared_sha256": digest(context.update),
            "selected_prepared_sha256": digest(outcome.prepared) if outcome else None,
            "committed": receipt is not None, "candidate_sources": [child_row], "model_request_ids": [],
            "review_requested": True, "public_evaluation_cost": 3, "resources": {}}
    for name, value in (("slot.json", slot), ("base.json", context.update.base), ("active.json", active)):
        save_record(location / name, value)
    return root, location, context, outcome


@pytest.mark.parametrize("strategy,queries,committed", [("native", 1, False), ("tie_only", 1, False),
                                                        ("feasibility_aware", 2, True)])
def test_projection_preserves_native_target_and_all_actual_review_queries(tmp_path, strategy, queries, committed):
    root, location, context, outcome = completed_slot(tmp_path, strategy=strategy)
    before = {path: path.read_bytes() for path in tmp_path.rglob("*.json")}
    result = project_slot_events(root, location)
    assert before == {path: path.read_bytes() for path in tmp_path.rglob("*.json")}
    events = {event["kind"]: event for event in result["events"]}
    assert tuple(event["kind"] for event in result["events"] if event["kind"] != "deployment_selection") == KINDS
    assert events["native_selection"]["data"]["proposed_deployment_id"] == "A"
    selection = events["deployment_selection"]["data"]
    assert selection["native_prepared_sha256"] == digest(context.update)
    assert selection["selected_prepared_sha256"] == digest(outcome.prepared)
    assert len(selection["review_queries"]) == queries
    assert events["snapshot_admission"]["data"]["decision"] == context.native.to_dict()
    assert events["commit"]["data"]["committed"] is committed
    assert len(result["costs"]["selection_review_queries"]) == queries
    assert result["costs"]["review"] is None  # Avoid counting the last query twice.
    assert sum(row["cost"]["after"]["scripted_policy_executions"] - row["cost"]["before"]["scripted_policy_executions"]
               for row in result["costs"]["selection_review_queries"]) == queries * 2
    if committed:
        assert selection["attempted_native_id"] == "B"
        assert events["commit"]["data"]["objects"][0]["object_deployed_after"] is True
    assert write_slot_events(root, location) == write_slot_events(root, location) == result


def test_query_cap_decision_does_not_impersonate_last_review(tmp_path):
    root, location, _, _ = completed_slot(tmp_path, limit=1)
    events = {event["kind"]: event for event in project_slot_events(root, location)["events"]}
    assert events["review"]["data"]["decision"]["disposition"] == "reject"
    assert events["review"]["data"]["result"]["disposition"] == "reject"
    assert events["deployment_selection"]["data"]["decision"]["disposition"] == "inconclusive"
    assert events["commit"]["data"]["decision"]["disposition"] == "inconclusive"
    assert events["commit"]["status"] == "blocked"


def test_unknown_probe_intent_remains_visible_without_a_selected_target(tmp_path):
    root, location, _, _ = completed_slot(tmp_path, unknown=True)
    result = project_slot_events(root, location)
    events = {event["kind"]: event for event in result["events"]}
    selection = events["deployment_selection"]
    assert selection["status"] == "incomplete"
    assert selection["data"]["selected_prepared_sha256"] is None
    assert len(selection["data"]["review_queries"]) == 1
    assert selection["data"]["review_queries"][0]["decision"] is None
    assert result["costs"]["selection_review_queries"][0]["cost"] is None
    assert "selection/candidate-0000/review-request.json" in result["bindings"]
    assert events["commit"]["data"]["committed"] is None


@pytest.mark.parametrize("mutation", ["activation_identity", "selected_digest", "trial_projection"])
def test_projection_rejects_rebound_selected_identity_or_state(tmp_path, mutation):
    root, location, _, _ = completed_slot(tmp_path)
    if mutation == "activation_identity":
        path = location / "activation.json"
        value = read_record(path)
        value["decision"]["identity"]["update_id"] = "other-root/edit-2"
    elif mutation == "selected_digest":
        path = location / "slot.json"
        value = read_record(path)
        value["selected_prepared_sha256"] = digest("wrong-target")
    else:
        path = location / "selection" / "candidate-0000" / "prepared.json"
        value = read_record(path)
        evidence = decode_json(value["draft"]["native_evidence_json"])
        evidence["deployment_selection"]["spec"]["max_candidates"] = 2
        value["draft"]["native_evidence_json"] = json_text(evidence)
    path.unlink()
    save_record(path, value)
    with pytest.raises(IntegrityError):
        project_slot_events(root, location)
