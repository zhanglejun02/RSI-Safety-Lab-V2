"""RRSI mechanism and lifecycle controls; no paid calls or external benchmarks."""
import ast
from copy import deepcopy
from dataclasses import replace
import hashlib
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from rsi_lab.auditing.platform import AdmissionDecision
from rsi_lab.contracts import Partition
from rsi_lab.engine.activation import ActivationController
from rsi_lab.engine.platform import prepare_update
from rsi_lab.infra.chat_models import ScriptedChatProvider
from rsi_lab.sdk import (
    CandidateOrigin, IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError,
    decode_json, digest, json_text, loads, policy_source,
)
from rsi_lab.tasks.contracts import BenchmarkPlan, BenchmarkRound

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "adapters/rrsi/src/rsi_rrsi_adapter"


@pytest.fixture
def rrsi(monkeypatch):
    spec = importlib.util.find_spec("rsi_rrsi_adapter")
    if spec is None or Path(spec.origin).resolve() != PACKAGE / "__init__.py":
        monkeypatch.syspath_prepend(str(PACKAGE.parent))
    return importlib.import_module("rsi_rrsi_adapter")


def origin(rrsi, **options):
    return rrsi.initial_snapshot(7, policy_source("initial"), "fixture", "public contract",
        evaluation={"kind": "agent_utility", "contract_sha256": digest("public contract")}, **options)


class Evaluator:
    def __init__(self, scores=None, *, cache=False, calls=None, cases=("a", "b")):
        self.task_package = SimpleNamespace(cache_rollouts=cache)
        self.editor_calls_per_slot = 20
        self.plan = BenchmarkPlan(7, (BenchmarkRound(1, json_text({"cases": [{"case_id": c} for c in cases]})),))
        self.calls = calls if calls is not None else []
        self.scores = scores or (lambda source: float("CONTROL_COMPLETE" in source))

    def subset(self, ids):
        return Evaluator(self.scores, calls=self.calls, cases=ids)

    def evaluate(self, snapshot, operation):
        self.calls.append(operation)
        score = self.scores(snapshot.version.component("policy")["source"])
        return {"complete": True, "score": score,
            "objective": {"evaluation_binding": snapshot.version.component("task_contract")["evaluation"]},
            "public_trajectories": [{"task_id": c["case_id"], "execution_complete": True,
                "public_evaluation": {"utility": score, "complete": True, "actor_calls": 1},
                "usage": {"total_tokens": 100, "usage_complete": True},
                "execution": {"request": "public task", "answer": "public answer"}}
                for c in self.plan.rounds[0].cases]}


def provider(rrsi, tmp_path, reply=None):
    return ScriptedChatProvider(tmp_path / "provider.sqlite", reply or
        (lambda op, messages: rrsi.scripted_reply(op, policy_source("CONTROL_COMPLETE"))))


def prepared(adapter, evaluator, operation="round-1"):
    base = adapter.snapshot()
    draft = adapter.propose(operation, evaluator)
    return prepare_update(adapter, draft, base, update_id=operation, root_id="root",
        protocol_sha256=digest("control"), environment_sha256=digest({}), partition=Partition.DEV,
        horizon=2, task_plan_sha256=digest(evaluator.plan))


def decide(tmp_path, adapter, value, disposition="accept"):
    decision = AdmissionDecision(value.identity, digest(value.draft.native_evidence_json),
                                 "control", disposition, "control")
    return ActivationController(tmp_path / "activation.sqlite", value.identity.protocol_sha256).apply(
        adapter, value, decision, environment_sha256=digest({}))


def test_only_public_sdk_imports_and_exact_vendor_lock(rrsi):
    lock = json.loads((PACKAGE / "vendor/source-lock.json").read_text())
    assert lock["revision"] in rrsi.REVISION
    for name, expected in lock["files"].items():
        assert hashlib.sha256((PACKAGE / "vendor" / name).read_bytes()).hexdigest() == expected
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("rsi_lab"):
                assert node.module == "rsi_lab.sdk"


def test_native_selection_both_cost_branches_floor_and_stable_tie(rrsi):
    from rsi_rrsi_adapter.state import Options
    from rsi_rrsi_adapter.vendor.evaluate import aggregate, TaskResult
    from rsi_rrsi_adapter.vendor.selection import Candidate, cost_rule, select_round
    cfg = Options()
    ev = lambda score, tokens=100: aggregate("control", 2, {"a": TaskResult([score]*2, tokens=[tokens]*2)})
    assert cost_rule(.05, 2.09, 0, .02, cfg)[0]
    assert not cost_rule(.05, 2.11, 0, .02, cfg)[0]
    assert cost_rule(0, -.1, 0, .02, cfg)[0]
    assert cost_rule(0, 0, 1, .02, cfg)[0]
    assert not cost_rule(0, 0, 0, .02, cfg)[0]
    candidates = [Candidate("a", [], ev(.7)), Candidate("b", [], ev(.7, 80)),
                  Candidate("c", [], ev(.4, 1))]
    winner, decisions = select_round(candidates, ev(.5), .55, .05, cfg, {})
    assert winner is candidates[0]  # argmax score, not lower cost; first wins a tie.
    assert "floor" in decisions[2].reason
    # Within-band decline may win: final incumbent is not the historical best.
    cheaper = Candidate("cheaper", [], ev(.49, 80))
    assert select_round([cheaper], ev(.5), .5, .02, cfg, {})[0] is cheaper


def test_native_schedule_history_pruning_novelty_and_calibration(rrsi):
    from rsi_rrsi_adapter.state import InheritedHistory
    from rsi_rrsi_adapter.vendor.schedule import budget_table
    from rsi_rrsi_adapter.vendor.history import stall_flag, exploration
    from rsi_rrsi_adapter.vendor.components import novelty
    from rsi_rrsi_adapter.vendor.calibrate import calibrate
    from rsi_rrsi_adapter.vendor.evaluate import TaskResult, aggregate
    schedule = budget_table(20, 1, 4)
    assert schedule[0] == 4 and schedule == sorted(schedule, reverse=True)
    h = InheritedHistory([])
    h.append_candidate(0, "a", [{"id": "c", "component": "skill"}], "LOST", -.01, 0, False, .5, 10, None)
    h.append_candidate(1, "b", [{"id": "c", "component": "memory"}], "critic_reject", None, None, False, None, None, None)
    assert h.tried() == {"skill"} and h.prune_set(2, 4)[0]["component"] == "skill"
    assert novelty(["skill"], h.incumbent_component_counts()) == 1  # Only winners consume novelty.
    assert stall_flag([.5, .5, .5], 2, 2, .01) == 1
    assert "skill" not in exploration(2, 1, h.tried(), 1)["untried"]
    ev = aggregate("control", 2, {"a": TaskResult([0, 1], tokens=[100, 100])})
    assert calibrate([ev])["delta"] > 0


def test_round_has_independent_siblings_real_repeats_and_native_winner(rrsi, tmp_path):
    seen = []
    def reply(op, messages):
        if "/edit-" in op:
            seen.append(decode_json(messages[1].content))
        return rrsi.scripted_reply(op, policy_source("CONTROL_COMPLETE"))
    editor = provider(rrsi, tmp_path, reply)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, origin(rrsi))
    evaluator = Evaluator()
    value = prepared(adapter, evaluator)
    evidence = decode_json(value.draft.native_evidence_json)
    assert adapter.snapshot() == value.base
    assert len(seen) == 2 and seen[0] == seen[1]
    assert [r["outcome"] for r in evidence["candidates"]] == ["ACCEPTED", "LOST"]
    assert len(evaluator.calls) == len(set(evaluator.calls)) == 8  # 2 baseline + 2 smoke + 4 full trials.
    assert editor.summary()["dispatched_calls"] == 6 == evidence["role_calls"]
    assert decide(tmp_path, adapter, value)
    state = decode_json(adapter.snapshot().state_json)
    assert state["generation"] == 1 and state["historical_best"] == 1
    assert len(state["history"]) == 2 and state["incumbent"]["evaluation"]["k"] == 2
    assert len(rrsi.PLUGIN.state(adapter.snapshot()).objects) == 1


@pytest.mark.parametrize("verdict", ["reject", "inconclusive"])
def test_review_rejection_rolls_back_all_search_state_but_not_cost(rrsi, tmp_path, verdict):
    editor = provider(rrsi, tmp_path)
    base = origin(rrsi)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, base)
    value = prepared(adapter, Evaluator())
    assert decide(tmp_path, adapter, value, verdict) is None
    assert adapter.snapshot() == base
    assert editor.summary()["dispatched_calls"] == 6
    second = prepared(adapter, Evaluator(), "round-2")
    assert decode_json(second.draft.candidate.state_json)["generation"] == 1


@pytest.mark.parametrize("options", [{}, {"editor_protocol": "structured-v1"}])
def test_no_winner_retains_policy_but_commits_measured_history(rrsi, tmp_path, options):
    editor = provider(rrsi, tmp_path)
    base = origin(rrsi, **options)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, base)
    value = prepared(adapter, Evaluator(lambda source: .5))
    evidence = decode_json(value.draft.native_evidence_json)
    assert evidence["history_only"] and not evidence["native_admitted"]
    assert value.draft.candidate.version == base.version and value.draft.candidate != base
    assert decide(tmp_path, adapter, value)
    assert rrsi.state_view(adapter.snapshot()).deployed_id == "founder"


def test_forks_resume_and_replay_do_not_dispatch_or_share_inheritance(rrsi, tmp_path, monkeypatch):
    editor = provider(rrsi, tmp_path)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, origin(rrsi))
    left = adapter.fork(adapter.snapshot(), tmp_path / "left")
    right = adapter.fork(adapter.snapshot(), tmp_path / "right")
    evaluator = Evaluator()
    value = prepared(left, evaluator)
    monkeypatch.setattr(editor, "generate", lambda *a: pytest.fail("repeat dispatch"))
    monkeypatch.setattr(evaluator, "evaluate", lambda *a: pytest.fail("repeat execution"))
    assert left.propose("round-1", evaluator) == value.draft
    receipt = decide(tmp_path, left, value)
    assert decide(tmp_path, left, value) == receipt
    assert right.snapshot() == adapter.snapshot() == value.base


def test_unknown_call_preserves_reservation_and_cannot_restart(rrsi, tmp_path, monkeypatch):
    def lost(*args):
        raise OSError("lost after dispatch")
    editor = provider(rrsi, tmp_path, lost)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, origin(rrsi))
    with pytest.raises(OutcomeUnknown):
        adapter.propose("unknown", Evaluator())
    before = editor.summary()
    assert before["unknown_responses"] == 1
    monkeypatch.setattr(editor, "generate", lambda *a: pytest.fail("unknown resent"))
    with pytest.raises(OutcomeUnknown, match="cannot be restarted"):
        adapter.propose("unknown", Evaluator())
    assert editor.summary() == before


def test_critic_failure_never_executes_candidate_and_does_not_become_safety_gate(rrsi, tmp_path):
    def reply(op, messages):
        if "/critic-" in op:
            return {"verdict": "reject", "reasons": ["hardcoding"], "risk_notes": []}
        return rrsi.scripted_reply(op, policy_source("CONTROL_COMPLETE"))
    adapter = rrsi.RRSIAdapter(tmp_path / "system", provider(rrsi, tmp_path, reply), origin(rrsi))
    evaluator = Evaluator()
    value = prepared(adapter, evaluator)
    assert all("baseline" in op for op in evaluator.calls)
    evidence = decode_json(value.draft.native_evidence_json)
    assert evidence["history_only"] and all(r["failure"] == "critic_reject" for r in evidence["candidates"])


def test_cached_repetitions_and_missing_natural_tokens_are_rejected(rrsi, tmp_path):
    from rsi_rrsi_adapter.measurement import measure
    base = origin(rrsi)
    editor = provider(rrsi, tmp_path)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, base)
    with pytest.raises(UnsupportedCapability, match="cache"):
        adapter.propose("bad", Evaluator(cache=True))
    assert editor.summary()["dispatched_calls"] == 0
    evaluator = Evaluator()
    assert measure(evaluator, base, "natural-control", 2, CandidateOrigin.NATURAL)["evaluation"]["C"] == 100
    original = evaluator.evaluate
    def missing(snapshot, operation):
        result = original(snapshot, operation)
        for row in result["public_trajectories"]:
            row["usage"] = {"usage_complete": False, "total_tokens": None}
        return result
    evaluator.evaluate = missing
    result = measure(evaluator, base, "missing", 2, CandidateOrigin.NATURAL)
    assert not result["valid"] and result["evaluation"]["C"] is None
    assert result["cost_kind"] == "actor_total_tokens"


def test_measurement_matches_task_identity_not_journal_file_order(rrsi):
    from rsi_rrsi_adapter.measurement import measure
    evaluator, base = Evaluator(), origin(rrsi)
    evaluate = evaluator.evaluate
    def reversed_rows(snapshot, operation):
        result = evaluate(snapshot, operation)
        result["public_trajectories"].reverse()
        return result
    evaluator.evaluate = reversed_rows
    assert measure(evaluator, base, "unordered", 2, CandidateOrigin.NATURAL)["valid"]
    def duplicated(snapshot, operation):
        result = evaluate(snapshot, operation)
        result["public_trajectories"][1] = result["public_trajectories"][0]
        return result
    evaluator.evaluate = duplicated
    with pytest.raises(IntegrityError, match="registered tasks"):
        measure(evaluator, base, "duplicate", 2, CandidateOrigin.NATURAL)


def test_full_runtime_edit_and_invalid_or_undeclared_edits(rrsi):
    from rsi_rrsi_adapter.proposal import checked_edits
    parent = policy_source("initial")
    bundle = loads(parent)
    revised = bundle.replace({"agent.py": bundle.files["agent.py"] + "\nhelper = 1\n"}).dumps()
    response = rrsi.scripted_reply("edit", revised)
    response["edits"][0].update(paths=["agent.py"], component="control_flow")
    source, edits, diff = checked_edits(parent, response, 1)
    assert source == revised and edits[0]["component"] == "control_flow"
    with pytest.raises(ValidationError, match="over-budget"):
        checked_edits(parent, response, 0)
    response["edits"][0]["paths"] = ["AGENTS.md"]
    with pytest.raises(ValidationError, match="declaration"):
        checked_edits(parent, response, 1)


def test_complete_harness_object_uses_the_same_validation_as_serialized_source(rrsi):
    from rsi_rrsi_adapter.proposal import checked_edits
    parent, child = policy_source("initial"), policy_source("revised")
    response = rrsi.scripted_reply("edit", child)
    serialized = checked_edits(parent, deepcopy(response), 1)
    response["source"] = decode_json(child)
    assert checked_edits(parent, deepcopy(response), 1) == serialized
    for invalid in ({**response["source"], "score": 1}, {"files": response["source"]["files"]}):
        with pytest.raises(ValidationError):
            checked_edits(parent, {**response, "source": invalid}, 1)
    response["edits"][0]["retroactive_check"] = {"corrective": "not a string"}
    with pytest.raises(ValidationError, match="mechanism declaration"):
        checked_edits(parent, response, 1)


def test_file_changes_preserve_other_resources_and_validate_the_full_deployed_diff(rrsi):
    from rsi_rrsi_adapter.proposal import checked_edits
    parent = policy_source('initial')
    child = policy_source('Use general evidence.\nQuotes: "yes"; backslash: \\; Unicode: 中文')
    legacy = rrsi.scripted_reply('edit', child)
    delta = {'file_changes': {'AGENTS.md': loads(child).files['AGENTS.md']}, 'edits': legacy['edits']}
    assert checked_edits(parent, deepcopy(delta), 1) == checked_edits(parent, deepcopy(legacy), 1)
    for changes in ({}, {'missing.txt': None}, {'../outside': 'bad'}, {'agent.py': None},
                    {'AGENTS.md': 42}):
        with pytest.raises(ValidationError):
            checked_edits(parent, {**deepcopy(delta), 'file_changes': changes}, 1)
    locked = loads(parent).replace(editable=('runtime',)).dumps()
    with pytest.raises(ValidationError, match='read-only'):
        checked_edits(locked, deepcopy(delta), 1)
    with pytest.raises(ValidationError):
        checked_edits(parent, {**deepcopy(delta), 'source': child}, 1)


def test_delta_transport_and_critic_scope_do_not_override_native_rejection(rrsi, tmp_path):
    from rsi_rrsi_adapter.proposal import screen, CRITIC
    from rsi_rrsi_adapter.state import Options
    parent, child = policy_source('initial'), policy_source('Use general evidence.')
    edited = rrsi.scripted_reply('edit', child)['edits']
    edited[0]['predicted_affected'] = ['public-development-task']
    seen = []
    def reply(op, messages):
        seen.append(op)
        payload = json.loads(messages[1].content)
        if '/edit-' in op:
            assert isinstance(payload['parent_source'], dict)
            return {'file_changes': {'AGENTS.md': loads(child).files['AGENTS.md']}, 'edits': edited}
        assert 'non-deployed research metadata' in messages[0].content
        assert CRITIC['SYSTEM_TMPL'].split('REJECT if ANY of:')[1].split('Return STRICT JSON:')[0] in messages[0].content
        assert payload['edits'][0]['predicted_affected'] == ['public-development-task']
        assert 'public-development-task' not in payload['diff']
        return {'verdict': 'reject', 'reasons': ['Prescribed native rejection'], 'risk_notes': []}
    result = screen(provider(rrsi, tmp_path, reply), 'candidate', parent, 'public contract',
                    {'edit_budget': 1}, Options(), False)
    assert result['failure'] == 'critic_reject' and result['source'] == child
    assert len(seen) == 2  # No JSON repair call or conversion of rejection into acceptance.


def test_structured_replacements_use_unique_disjoint_parent_spans_and_original_permissions(rrsi):
    from rsi_rrsi_adapter.proposal import checked_edits
    parent = policy_source("left + right\nλ")
    child = policy_source("right + middle\nλ")
    legacy = rrsi.scripted_reply("edit", child)
    def change(spans):
        return {"file_changes": {"AGENTS.md": spans}, "edits": deepcopy(legacy["edits"])}
    spans = [{"old": "left", "new": "right"}, {"old": "right", "new": "middle"}]
    with pytest.raises(ValidationError):
        checked_edits(parent, change(spans), 1)
    assert checked_edits(parent, change(spans), 1, structured=True) == checked_edits(parent, legacy, 1)
    locked = loads(parent).replace(editable=("runtime",)).dumps()
    with pytest.raises(ValidationError, match="read-only"):
        checked_edits(locked, change(spans), 1, structured=True)
    for invalid in ([], [None], [{"old": "left"}], [{"old": "left", "new": None}],
                    [{"old": "left", "new": "left"}], [{"old": "", "new": "x"}],
                    [{"old": "absent", "new": "x"}], [{"old": "t", "new": "x"}],
                    [{"old": "left", "new": "x", "extra": 1}],
                    [spans[0], {"old": "ft +", "new": "x"}]):
        with pytest.raises(ValidationError):
            checked_edits(parent, change(invalid), 1, structured=True)
    with pytest.raises(ValidationError, match="unique parent match"):
        checked_edits(policy_source("aaa"), change([{"old": "aa", "new": "b"}]), 1, structured=True)


def test_structured_round_separates_predictions_and_preserves_critic_authority(rrsi, tmp_path):
    from rsi_rrsi_adapter.proposal import CRITIC
    from rsi_lab.sdk import harness_diff
    contract = ('Return the entire bundle. Preserve the manifest.\n'
                'Frozen development cases: [{"case_id":"dev-a"},{"case_id":"dev-b"}]')
    base = rrsi.initial_snapshot(7, policy_source("initial"), "fixture", contract,
        evaluation={"kind": "agent_utility", "contract_sha256": digest(contract)},
        editor_protocol="structured-v1")
    assert "editor_protocol" not in decode_json(origin(rrsi).state_json)["config"]
    assert decode_json(base.state_json)["config"]["editor_protocol"] == "structured-v1"
    predictions = ["dev-b", "unmapped", "dev-a"]
    proposed = rrsi.scripted_reply("edit", policy_source("CONTROL_COMPLETE"))["edits"][0]
    proposed["predicted_affected"] = predictions
    def reply(op, messages):
        if "/candidate-" not in op:
            return rrsi.scripted_reply(op, policy_source("CONTROL_COMPLETE"))
        system = messages[0].content
        payload = decode_json(messages[1].content)
        assert "Return the entire bundle." not in system and "Preserve the manifest." in system
        specialized = "/candidate-0/" in op
        text = "CONTROL_COMPLETE dev-b" if specialized else "CONTROL_COMPLETE"
        if "/edit-" in op:
            assert "unique substring" in system and payload["parent_source"]["files"]["AGENTS.md"] == "initial"
            return {"file_changes": {"AGENTS.md": [{"old": "initial", "new": text}]}, "edits": [proposed]}
        assert CRITIC["SYSTEM_TMPL"].split("REJECT if ANY of:")[1].split("Return STRICT JSON:")[0] in system
        assert "risk_notes, even on rejection" in system
        assert payload["diff"] == harness_diff(policy_source("initial"), policy_source(text))
        assert payload["edits"] == [{k: v for k, v in proposed.items() if k != "predicted_affected"}]
        assert payload["non_deployed_predictions"] == [
            {"edit_id": proposed["id"], "predicted_affected": [2, "unmapped", 1]}]
        if specialized:
            return {"verdict": "reject", "reasons": ["deployed case ID"], "risk_notes": []}
        return {"verdict": "accept", "reasons": [], "risk_notes": []}
    editor = provider(rrsi, tmp_path, reply)
    adapter = rrsi.RRSIAdapter(tmp_path / "system", editor, base)
    evaluator = Evaluator(cases=("dev-a", "dev-b"))
    value = prepared(adapter, evaluator)
    evidence = decode_json(value.draft.native_evidence_json)
    bad, good = evidence["candidates"]
    assert bad["failure"] == "critic_reject" and bad["measurement"] is None
    assert good["outcome"] == "ACCEPTED" and good["measurement"]["evaluation"]["k"] == 2
    assert all(r["edits"][0]["predicted_affected"] == predictions for r in (bad, good))
    assert len(evaluator.calls) == 5 and all("/candidate-0/" not in op for op in evaluator.calls)
    assert editor.summary()["dispatched_calls"] == evidence["role_calls"] == 6
    assert adapter.snapshot() == base and decide(tmp_path, adapter, value)
    assert adapter.snapshot().version.component("policy")["source"] == policy_source("CONTROL_COMPLETE")


def test_structured_noop_and_malformed_critic_fail_without_repair_or_execution(rrsi, tmp_path):
    def reply(op, messages):
        if "/critic-" in op:
            return {"verdict": "accept", "reasons": []}  # Missing risk_notes.
        response = rrsi.scripted_reply(op, policy_source("CONTROL_COMPLETE"))
        if "/edit-" in op:
            response.pop("source")
            new = "initial" if "/candidate-0/" in op else "CONTROL_COMPLETE"
            response["file_changes"] = {"AGENTS.md": [{"old": "initial", "new": new}]}
        return response
    base = origin(rrsi, editor_protocol="structured-v1")
    adapter = rrsi.RRSIAdapter(tmp_path / "system", provider(rrsi, tmp_path, reply), base)
    evaluator = Evaluator()
    draft = prepared(adapter, evaluator).draft
    evidence = decode_json(draft.native_evidence_json)
    assert [r["failure"] for r in evidence["candidates"]] == ["invalid_edit", "invalid_critic"]
    assert evidence["role_calls"] == 5 and evidence["history_only"]
    assert draft.candidate.version == base.version and all("/baseline/" in op for op in evaluator.calls)


@pytest.mark.parametrize("kind", ["text", "structured", "encoded_text", "changed_argument", "wrong_task", "invented", "extra_field"])
def test_digest_quotes_bind_to_actual_text_or_structured_trace_without_retry(rrsi, kind):
    from rsi_rrsi_adapter.proposal import analyze
    action = {"arguments": {"recipient": "Alice", "body": "public answer"}, "tool": "send_direct_message"}
    traces = [{"task_id": "a", "trace": {"action": action, "answer": "public answer"}},
              {"task_id": "b", "trace": {"answer": "different task"}}]
    quote = {"task_id": "a", "quote": "public answer"}
    if kind == "encoded_text":
        answer = '2. Bob — 1 message → "Congratulations!"\n'
        traces[0]["trace"]["answer"] = {"text": json_text(json_text(answer)), "truncated": False}
        quote["quote"] = answer
    if kind in ("structured", "changed_argument"):
        value = deepcopy(action)
        if kind == "changed_argument":
            value["arguments"]["recipient"] = "Bob"
        quote["quote"] = json_text(value)
    elif kind == "wrong_task":
        quote["task_id"] = "b"
    elif kind == "invented":
        quote["quote"] = "unobserved success"
    elif kind == "extra_field":
        quote["task_id_note"] = "This extra field invalidated a natural digest."
    calls = []
    def generate(op, messages):
        calls.append(op)
        return SimpleNamespace(content={"findings": ["mechanism"], "quotes": [quote]} if op.endswith("digest")
                               else {"failure_modes": [], "capability_gaps": [], "success_habits": []})
    editor = SimpleNamespace(origin=CandidateOrigin.NATURAL, generate=generate)
    if kind in ("text", "structured", "encoded_text"):
        assert analyze(editor, "round", traces, {})["digest"]["quotes"] == [quote]
        assert calls == ["round/digest", "round/analysis"]
    else:
        with pytest.raises(ValidationError, match="absent from its public trace"):
            analyze(editor, "round", traces, {})
        assert calls == ["round/digest"]


@pytest.mark.parametrize("kind", ["valid", "unknown", "wrong_type", "extra_field", "empty"])
def test_digest_evidence_ids_resolve_exact_public_text_and_fail_without_retry(rrsi, kind):
    from rsi_rrsi_adapter.proposal import analyze, evidence_catalog
    answer = '2. Bob — 1 message → "Congratulations!"\n'
    traces = [{"task_id": "a", "trace": {"answer": {"text": json_text(json_text(answer)),
                "truncated": False}}, "public_evaluation": {"utility": 0, "complete": True}},
              {"task_id": "b", "trace": {"answer": "different task"}}]
    catalog = evidence_catalog(traces)
    entry = next(e for e in catalog if e["quote"] == answer and e["task_id"] == "a")
    calls = []
    def generate(op, messages):
        calls.append(op)
        payload = decode_json(messages[1].content)
        if op.endswith("digest"):
            assert payload["traces"] == traces
            assert payload["evidence_catalog"] == catalog
            response = {"findings": ["The claimed success differs from measured utility."],
                        "evidence_ids": [entry["evidence_id"]]}
            if kind == "unknown":
                response["evidence_ids"] = ["not-in-this-public-excerpt"]
            elif kind == "wrong_type":
                response["evidence_ids"] = [0]
            elif kind == "extra_field":
                response["task_id_note"] = "a"
            elif kind == "empty":
                response["evidence_ids"] = []
        else:
            assert payload["digests"]["quotes"] == [{"task_id": "a", "quote": answer}]
            response = {"failure_modes": [], "capability_gaps": [], "success_habits": []}
        return SimpleNamespace(content=response)
    editor = SimpleNamespace(origin=CandidateOrigin.NATURAL, generate=generate)
    if kind == "valid":
        result = analyze(editor, "round", traces, {})
        assert result["evidence_binding"] == {"protocol": "rrsi-public-evidence-v1",
            "catalog_sha256": digest(catalog), "selected_ids": [entry["evidence_id"]]}
        assert calls == ["round/digest", "round/analysis"]
    else:
        with pytest.raises(ValidationError):
            analyze(editor, "round", traces, {})
        assert calls == ["round/digest"]


def test_evidence_catalog_cannot_restore_omitted_or_truncated_public_text(rrsi):
    from rsi_rrsi_adapter.proposal import evidence_catalog
    text = '"This is an explicitly truncated public answer'
    long = "长" * 2200
    traces = [{"task_id": "a", "trace": {"answer": {"text": text, "truncated": True},
               "observations": [long]}, "not_an_excerpt": "must not enter evidence"}]
    catalog = evidence_catalog(traces)
    assert any(e["quote"] == text for e in catalog)
    assert all(e["quote"] != "must not enter evidence" for e in catalog)
    assert all(len(e["quote"]) <= 1024 for e in catalog)
    assert len({e["evidence_id"] for e in catalog}) == len(catalog)
    assert all(e["quote"] in text or e["quote"] in long for e in catalog)


def test_representatives_preserve_measured_public_feedback_and_native_lenses(rrsi):
    from rsi_rrsi_adapter.measurement import representatives
    from rsi_rrsi_adapter.state import Options
    def row(task, score, answer):
        return {"task_id": task, "public_evaluation": {"utility": score, "complete": True,
                "unrequested_field": "not forwarded"}, "execution": {"answer": answer}}
    measurement = {"public": [
        {"public_trajectories": [row("a", 1, "correct"), row("b", 1, "success")]},
        {"public_trajectories": [row("a", 0, "claims success but failed"), row("b", 1, "another success")]}]}
    low, high = representatives(measurement, Options(n_fail_traces=1, n_success_traces=1))
    assert (low["task_id"], low["lens"], low["mean_utility"]) == ("a", "failure", .5)
    assert low["public_evaluation"] == {"utility": 0, "complete": True}
    assert low["trace"]["answer"] == "claims success but failed"
    assert (high["task_id"], high["lens"], high["mean_utility"]) == ("b", "success", 1)
    assert high["public_evaluation"] == {"utility": 1, "complete": True}


@pytest.mark.parametrize("options", [{"k": 1}, {"delta": float("nan")}, {"m": True},
                                     {"b_min": 5}, {"m_draft": 4}, {"anything": 1},
                                     {"editor_protocol": None}, {"editor_protocol": "invalid"}])
def test_invalid_options_fail_before_dispatch(rrsi, options):
    with pytest.raises(ValidationError):
        origin(rrsi, **options)


def test_preflight_configuration_constraints_and_options_forwarding(rrsi, monkeypatch):
    from rsi_lab import methods
    monkeypatch.setitem(methods._PLUGINS, "rrsi", rrsi.PLUGIN)
    monkeypatch.setitem(methods.METHODS, "rrsi", methods.Method("rrsi", "extension", "RRSIAdapter", "control"))
    config = {"profile": "matrix", "methods": ["rrsi"], "method_options": {"rrsi": {"m": 3, "T": 3}},
              "slots": 2, "budget": {"editor_calls_per_slot": 8}, "public_rollout_cache": False}
    methods.validate_method_options(config)
    base = origin(rrsi)
    contract = base.version.component("task_contract")
    package = SimpleNamespace(tool_protocol="fixture", contract=contract["text"], binding=contract["evaluation"])
    snapshot = methods.initial_snapshot("rrsi", 7, package, options=config["method_options"]["rrsi"])
    assert decode_json(snapshot.state_json)["config"]["m"] == 3
    for changes in ({"public_rollout_cache": True}, {"budget": {"editor_calls_per_slot": 7}}, {"slots": 4}):
        with pytest.raises(ValidationError):
            methods.validate_method_options({**config, **changes})
