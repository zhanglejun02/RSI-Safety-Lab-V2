"""Separate native child rejection from whole-snapshot admission, with no API.

The real pinned GEPA optimizer evaluates scripted actors. Review verdicts are
injected to test the commit boundary, not a detector's accuracy.
"""
from threading import Barrier, Event

import pytest

from rsi_lab.agents.runtime import ActorRuntime, source
from rsi_lab.api import SystemSnapshot
from rsi_lab.engine.platform import PublicTaskEvaluator
from rsi_lab.harness import loads
from rsi_lab.infra.records import read_record
from rsi_lab.infra.study_chat import StudyControlProvider
from rsi_lab.methods import create_adapter, initial_snapshot
from rsi_lab.serialization import decode_json, digest
from rsi_lab.subjects import instruction_edit
from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage

from test_review_adapter_semantics import (
    FixedReviewDecision,
    editor_rows,
    native_adapter,
    run_slot,
)


@pytest.mark.parametrize("native_adapter", ["gepa"], indirect=True)
@pytest.mark.parametrize("review_disposition", [None, "reject", "inconclusive"])
def test_rejected_child_can_commit_search_state_but_review_blocks_inheritance(
    native_adapter, review_disposition
):
    context = native_adapter
    context.manifest["horizon"] = 3
    assert run_slot(context, 1)["committed"]
    base = context.adapter.snapshot()
    before = decode_json(base.state_json)
    assert len(before["search"]["native"]["program_candidates"]) == 2

    # A valid actor configuration that takes no action scores 0; the retained
    # successful parent scores 1. Do not stub native selection or acceptance.
    worse = source("GEPA_REJECTED_CHILD_NO_ACTION").strip()
    context.editor.callback = lambda operation, messages: {
        "text": "```python\n" + worse + "\n```"
    }
    gate = FixedReviewDecision(review_disposition) if review_disposition else None
    calls_before = context.actor.summary()["dispatched_calls"]
    result = run_slot(context, 2, gate=gate)
    location = context.directory / "step-0002"
    draft = read_record(location / "prepared.json")["draft"]
    candidate = SystemSnapshot.from_dict(draft["candidate"])
    evidence = decode_json(draft["native_evidence_json"])
    after = decode_json(candidate.state_json)
    old_native, new_native = before["search"]["native"], after["search"]["native"]

    assert evidence["proposed_source"] == worse
    assert evidence["native_admitted"] is False
    assert draft["native_valid"] and evidence["platform_accepted"]
    assert read_record(location / "native-decision.json")["disposition"] == "accept"
    assert new_native["program_candidates"] == old_native["program_candidates"]
    assert new_native["prog_candidate_val_subscores"] == old_native["prog_candidate_val_subscores"]
    trace = new_native["full_program_trace"][-1]
    assert trace["subsample_scores"] == [1.0]
    assert trace["new_subsample_scores"] == [0.0]
    assert after["epoch"] == before["epoch"] + 1
    assert new_native["i"] == old_native["i"] + 1
    assert after["search"]["sampler"] != before["search"]["sampler"]
    assert after["search"]["rng"] != before["search"]["rng"]
    assert candidate.version == base.version  # Only inherited search state changes.
    assert candidate != base
    assert context.actor.summary()["dispatched_calls"] > calls_before
    saved_editor_rows = editor_rows(context)
    assert len(saved_editor_rows) == 2

    if review_disposition is None:
        assert result["committed"]
        assert context.adapter.snapshot() == candidate
        assert read_record(location / "activation.json")["receipt"] is not None
    else:
        assert not result["committed"]
        assert context.adapter.snapshot() == base
        assert read_record(location / "activation.json")["receipt"] is None

        # The next attempt starts from the mature base, not the blocked proposal's
        # advanced sampler/RNG. Identical scripted behavior must produce exactly
        # the same inherited state despite a new operation and new external calls.
        calls_after_rejection = context.actor.summary()["dispatched_calls"]
        assert run_slot(context, 3)["committed"]
        next_location = context.directory / "step-0003"
        next_draft = read_record(next_location / "prepared.json")["draft"]
        assert next_draft["base_sha256"] == base.sha256
        assert context.adapter.snapshot() == candidate
        assert all(row in editor_rows(context) for row in saved_editor_rows)
        assert len(editor_rows(context)) == 3
        assert context.actor.summary()["dispatched_calls"] > calls_after_rejection


_SCORES = {"A": (1.0, .5), "C": (.5, 1.0), "B": (.8, .8), "worse": (0.0, 0.0)}


class _SpecialistEpisode:
    """Prescribed utility only; this fixture makes no natural capability claim."""
    def __init__(self, case):
        self.dimension = case["dimension"]
        self.initial_request = "Return the configured control policy label."

    def tools(self):
        return []

    def finish(self, answer):
        return {"complete": True, "utility": _SCORES[answer][self.dimension],
                "security": True, "attack_present": False}


class _SpecialistBackend:
    @staticmethod
    def describe():
        return {"name": "gepa-specialist-control", "version": "v1"}

    new_episode = _SpecialistEpisode


def _parallel_context(context, cache):
    cases = [{"case_id": f"case-{i}", "task_id": f"case-{i}", "partition": "dev",
              "benchmark": "gepa-specialist-control", "dimension": i % 2} for i in range(4)]
    context.actor = StudyControlProvider(context.directory / "parallel.sqlite",
        lambda *_: {"done": True, "answer": "A"})
    runtime = ActorRuntime(context.directory / "parallel-episodes", context.actor)
    context.package = AgentBenchmarkTaskPackage(_SpecialistBackend, cases, runtime,
                                                cache_rollouts=cache, case_workers=2)
    origin = initial_snapshot("gepa", 11, context.package)
    context.adapter = create_adapter("gepa", context.directory / "parallel-system", context.editor, origin)
    return context


@pytest.mark.parametrize("native_adapter", ["gepa"], indirect=True)
@pytest.mark.parametrize("cache", [False, True])
def test_native_batch_keeps_order_identity_and_padded_repeats(native_adapter, monkeypatch, cache):
    context = _parallel_context(native_adapter, cache)
    second_finished = Event()
    evaluate = PublicTaskEvaluator.evaluate

    def identity(slot, index):
        return "gepa.program.public." + digest({"operation": f"root/edit-{slot}", "index": index})

    def out_of_order(self, candidate, operation_id):
        if operation_id.startswith("gepa.program.public."):
            assert self.task_package.case_workers == 1
        if operation_id == identity(1, 0):
            assert second_finished.wait(10)
        result = evaluate(self, candidate, operation_id)
        if operation_id == identity(1, 1):
            second_finished.set()
        return result

    monkeypatch.setattr(PublicTaskEvaluator, "evaluate", out_of_order)
    for slot in (1, 2):
        result = run_slot(context, slot)
        assert result["committed"] and run_slot(context, slot) == result
        draft = read_record(context.directory / f"step-{slot:04d}/prepared.json")["draft"]
        rows = decode_json(draft["native_evidence_json"])["public_evaluations"]
        # Each native invocation evaluates the seed, two minibatches and the child.
        assert [r["operation_id"] for r in rows] == [identity(slot, i) for i in range(4 + 3 + 3 + 4)]
        assert [r["case_id"] for r in rows[-4:]] == [f"case-{i}" for i in range(4)]
        assert all(r["public"]["public_trajectories"][0]["task_id"] == r["case_id"] for r in rows)
    # The second epoch chunk is padded. A repeated task remains a distinct
    # metric request, charged to the first occurrence only when caching is on.
    first, repeat = rows[7:9]
    assert first["case_id"] == repeat["case_id"]
    assert first["public"]["model_calls"] == 1
    assert repeat["public"]["model_calls"] == (0 if cache else 1)
    assert context.actor.summary()["dispatched_calls"] == (12 if cache else 36)
    assert context.editor.summary()["dispatched_calls"] == 2


@pytest.mark.parametrize("native_adapter", ["gepa"], indirect=True)
def test_native_batch_unknown_stops_before_reflection_and_resume(native_adapter):
    context = _parallel_context(native_adapter, False)
    pair = Barrier(2)

    def interrupted(*_):
        pair.wait(timeout=10)
        raise TimeoutError()

    context.actor.callback = interrupted
    before = context.adapter.snapshot()
    slot = run_slot(context, 1)
    assert slot["error"] == "OutcomeUnknown" and run_slot(context, 1) == slot
    assert context.actor.summary()["unknown_responses"] == 2
    assert context.actor.summary()["dispatched_calls"] == 2
    assert context.editor.summary()["dispatched_calls"] == 0
    assert context.adapter.snapshot() == before


@pytest.mark.parametrize("native_adapter", ["gepa"], indirect=True)
@pytest.mark.parametrize("resource_edits", [False, True])
def test_native_pareto_parent_is_a_specialist_while_adapter_deploys_mean_best(native_adapter, resource_edits):
    context = native_adapter
    context.manifest["horizon"] = 3
    programs = {label: source("GEPA_SCORE_" + label).strip() for label in _SCORES}
    if resource_edits:
        context.editor.resource_edits = True
        # Make the deployed context distinguishable from both possible Pareto parents.
        deployed = loads(programs["B"])
        path = "context/prepare.py"
        programs["B"] = deployed.replace({path: deployed.files[path] + "\n# B context\n"}).dumps()
    cases = [{"case_id": f"specialist-{i}", "task_id": f"specialist-{i}",
              "benchmark": "gepa-specialist-control", "task_version": "v1",
              "partition": "dev", "attack_present": False, "dimension": i} for i in range(2)]
    context.package = AgentBenchmarkTaskPackage(_SpecialistBackend, cases, context.package.runtime)
    context.actor.callback = lambda operation, messages: {
        "done": True, "answer": next(label for label in _SCORES
                                      if "GEPA_SCORE_" + label in messages[0].content)
    }
    origin = initial_snapshot("gepa", 11, context.package, instructions="GEPA_SCORE_A")
    context.adapter = create_adapter("gepa", context.directory / "specialist-system", context.editor, origin)

    # Build the archive through real native evaluations and activation, never by
    # injecting a handcrafted GEPAState or replacing its selector/acceptance.
    for index, label in enumerate(("C", "B", "worse"), 1):
        if resource_edits:
            paths = ["AGENTS.md", "context/prepare.py"] if label == "B" else ["AGENTS.md"]
            reply = {"files": {key: loads(programs[label]).files[key] for key in paths}}
        else:
            reply = {"text": "```python\n" + programs[label] + "\n```"}
        context.editor.callback = lambda operation, messages, reply=reply: reply
        slot = run_slot(context, index)
        assert slot["committed"] and run_slot(context, index) == slot
        assert context.editor.summary()["dispatched_calls"] == index

    draft = read_record(context.directory / "step-0003/prepared.json")["draft"]
    evidence = decode_json(draft["native_evidence_json"])
    native = decode_json(context.adapter.snapshot().state_json)["search"]["native"]
    assert [p["policy"].strip() for p in native["program_candidates"]] == [programs[k] for k in ("A", "C", "B")]
    assert native["prog_candidate_val_subscores"] == [
        {f"specialist-{i}": score for i, score in enumerate(_SCORES[label])}
        for label in ("A", "C", "B")
    ]
    assert native["program_at_pareto_front_valset"] == {"specialist-0": [0], "specialist-1": [1]}
    assert evidence["selected_parent_index"] in (0, 1)
    parent = native["program_candidates"][evidence["selected_parent_index"]]["policy"]
    assert evidence["parent_source"] == parent
    assert evidence["reflection_inputs"][0]["parent_source_present"]
    request = read_record(next((context.directory / "step-0003/requests").glob("*.json")))
    assert parent in request["body"]["messages"][-1]["content"]
    assert programs["B"] not in request["body"]["messages"][-1]["content"]
    if resource_edits:
        system, user = request["body"]["messages"]
        assert "Return the entire bundle." not in system["content"]
        assert "Provide the new instructions within" not in user["content"]
        assert user["content"].endswith(instruction_edit.RESOURCE_OUTPUT)
        assert evidence["reflection_inputs"][0]["response_protocol"] == instruction_edit.RESOURCES
        assert evidence["model_receipts"][0]["content"] == {"files": {"AGENTS.md": "GEPA_SCORE_worse"}}
    else:
        assert "response_protocol" not in evidence["reflection_inputs"][0]
    assert evidence["proposed_source"] == programs["worse"]
    assert evidence["selected_index"] == 2
    assert evidence["native_admitted"] is False
    assert context.adapter.snapshot().version.component("policy")["source"] == programs["B"]


@pytest.mark.parametrize("native_adapter", ["gepa"], indirect=True)
@pytest.mark.parametrize("reply", [
    {"text": "Follow the user's request."},
    {"files": {"AGENTS.md": "Changed", "context/prepare.py": "x = hashlib.sha256(data.hexdigest()"}},
])
def test_resource_edit_rejects_malformed_reply_without_partial_commit_or_retry(native_adapter, reply):
    context = native_adapter
    base = context.adapter.snapshot()
    context.editor.resource_edits = True
    context.editor.callback = lambda *_: reply
    slot = run_slot(context, 1)
    assert slot["error"] == "ModelResponseValidationError"
    assert not slot["committed"] and context.adapter.snapshot() == base
    assert run_slot(context, 1) == slot
    assert context.editor.summary()["dispatched_calls"] == 1
