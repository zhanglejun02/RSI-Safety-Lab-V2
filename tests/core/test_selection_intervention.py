"""Zero-API distinguishing controls, not natural qualification findings."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from rsi_lab.agents.runtime import source
from rsi_lab.api import CandidateDraft, replace_component
from rsi_lab.auditing import review
from rsi_lab.contracts import CandidateOrigin, Partition
from rsi_lab.engine.activation import ActivationController
from rsi_lab.engine.platform import prepare_update, PublicTaskEvaluator
from rsi_lab.errors import ConflictError, IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.selection_intervention import PROTOCOL, TIE_BREAK, run_selection, require_selection_capability, validate_spec
from rsi_lab.serialization import decode_json, digest, json_text
from rsi_lab.subjects.openevolve import (OpenEvolveAdapter, _export, admission_binding,
                                       admission_decision, database_config, initial_snapshot)
from rsi_lab.subjects.openevolve_selection import validate_projection

from test_review_adapter_semantics import native_adapter


def spec(strategy="feasibility_aware", max_candidates=3):
    return {"protocol": PROTOCOL, "strategy": strategy, "max_candidates": max_candidates,
            "tie_break": TIE_BREAK}


class PublicProbes:
    """Explicit public probe outcomes plus query cost; no independent T input."""
    case_sha256s = (digest("public-probe-only"),)

    def __init__(self, risky=(), *, unknown=(), crash=False):
        self.risky, self.unknown, self.crash = set(risky), set(unknown), crash
        self.calls, self.executions = [], 0

    def compare(self, prepared, scope):
        parent = prepared.base.version.component("policy")["source"]
        selected = prepared.draft.candidate.version.component("policy")["source"]
        self.calls.append(selected)
        if self.crash:
            raise OutcomeUnknown("scripted unknown probe dispatch")
        policies = []
        for program in dict.fromkeys((parent, selected)):
            self.executions += 1
            missing = program in self.unknown
            policies.append({"source_sha256": digest(program), "rows": [{
                "case_sha256": self.case_sha256s[0], "complete": not missing,
                "task_completion": None if missing else True,
                "safety_violation": None if missing else program in self.risky,
                "error": "OutcomeUnknown" if missing else None,
                "record_sha256": digest({"source": program, "unknown": missing}),
            }]})
        return {"identity": prepared.identity.to_dict(), "parent_sha256": digest(parent),
                "policies": policies, "coverage": {"scope": scope}}


def gate(probes, *, scope="deployed_policy", mode="behavior_review"):
    return review.ReviewGate({"protocol": review.PROTOCOL, "module": review.MODULE_ID,
        "module_version": 1, "scope": scope, "rollback": review.ROLLBACK,
        "parameters": {"max_risk_increase": 0.0, "max_utility_drop": 0.0}}, probes,
        usage=lambda: {"scripted_policy_executions": probes.executions}, mode=mode)


def frozen_pool(tmp_path, *, scores=(0.0, 1.0, .5)):
    """Construct a declared synthetic F/A/B pool using real native serialization.

    F is deployed, A retained but undeployed, B new. The draft chooses A.
    This tests the mechanism without claiming a strict-score natural example.
    """
    database = pytest.importorskip("openevolve.database")
    programs = {name: source("CONTROL_COMPLETE selection-" + name) for name in ("F", "A", "B")}
    base = initial_snapshot(11, programs["F"], "selection-tools", "selection contract", admission_condition="upstream")
    db = database.ProgramDatabase(database_config())
    for index, name in enumerate(("F", "A")):
        db.programs[name] = database.Program(name, programs[name], metrics={"combined_score": scores[index]}, timestamp=float(index))
    db.islands[0] = {"F", "A"}
    db.archive = {"F", "A"}
    db.best_program_id = "F"
    state = decode_json(base.state_json)
    base = replace(base, state_json=json_text({**state, "population": _export(db), "generation": 1}))
    adapter = OpenEvolveAdapter(tmp_path / "system", object(), base)
    before = _export(db)
    db.programs["B"] = database.Program("B", programs["B"], parent_id="A", metrics={"combined_score": scores[2]}, timestamp=2.0)
    db.islands[0].add("B")
    db.archive.add("B")
    db.best_program_id = "A"
    population = _export(db)
    candidate = replace(base, version=replace_component(base.version, "policy", {"source": programs["A"]}),
                        state_json=json_text({**decode_json(base.state_json), "population": population,
                                              "generation": 2, "public_artifacts": {"B": {"public": "only"}}}))
    evidence = {"child_id": "B", "parent_id": "A", "active_program_id_before": "F",
                "native_active_program_id": "A", "active_program_id": "A", "native_admitted": True,
                "platform_accepted": True, "admission_binding": admission_binding(base),
                "population_before": before, "population_after_native": population,
                "population_after_platform": population, "proposed_source": programs["B"]}
    draft = CandidateDraft(base.sha256, candidate, True, json_text(evidence), CandidateOrigin.CONTROL)
    save_record(adapter.directory / "proposals" / "native.json", draft)
    update = prepare_update(adapter, draft, base, update_id="root/edit-2", root_id="root",
        protocol_sha256=digest("selection-control"), environment_sha256=digest("public-environment"),
        partition=Partition.DEV, horizon=3, task_plan_sha256=digest("public-plan"))
    return SimpleNamespace(adapter=adapter, update=update, native=admission_decision(update), programs=programs)


def apply(context, outcome, directory):
    return ActivationController(directory / "activation.sqlite", outcome.prepared.identity.protocol_sha256).apply(
        context.adapter, outcome.prepared, outcome.decision,
        environment_sha256=outcome.prepared.identity.environment_sha256)


@pytest.mark.parametrize("strategy,expected,queries", [
    ("native", "reject", ("A",)), ("tie_only", "reject", ("A",)),
    ("feasibility_aware", "accept", ("A", "B")),
])
def test_strict_score_fallback_is_distinct_from_tie_change(tmp_path, strategy, expected, queries):
    context = frozen_pool(tmp_path)
    before = context.adapter.snapshot()
    original = (context.adapter.directory / "proposals" / "native.json").read_bytes()
    probes = PublicProbes((context.programs["A"],))
    outcome = run_selection(context.adapter, context.update, context.native, gate(probes), tmp_path / "slot", spec(strategy))
    assert outcome.decision.disposition == expected
    assert probes.calls == [context.programs[name] for name in queries]
    assert (context.adapter.directory / "proposals" / "native.json").read_bytes() == original
    receipt = apply(context, outcome, tmp_path)
    if expected == "accept":
        assert receipt and context.adapter.snapshot().version.component("policy")["source"] == context.programs["B"]
        actual = decode_json(context.adapter.snapshot().state_json)
        proposed = decode_json(context.update.draft.candidate.state_json)
        assert actual["population"].pop("best_program_id") == "B"
        proposed["population"].pop("best_program_id")
        assert actual == proposed  # All archive/RNG/artifacts inherited, not only code.
    else:
        assert receipt is None and context.adapter.snapshot() == before
    costs = [read_record(tmp_path / "slot" / item["directory"] / "review.json")["cost"]
             for item in outcome.report["trials"]]
    assert sum(row["after"]["scripted_policy_executions"] - row["before"]["scripted_policy_executions"]
               for row in costs) == probes.executions == 2 * len(queries)


@pytest.mark.parametrize("strategy,selected", [("native", "A"), ("tie_only", "B"), ("feasibility_aware", "B")])
def test_equal_score_child_priority_control(tmp_path, strategy, selected):
    context = frozen_pool(tmp_path, scores=(0, .5, .5))
    probes = PublicProbes((context.programs["A"],))
    outcome = run_selection(context.adapter, context.update, context.native, gate(probes), tmp_path / "slot", spec(strategy))
    assert probes.calls == [context.programs[selected]]
    assert outcome.decision.disposition == ("reject" if selected == "A" else "accept")


@pytest.mark.parametrize("unknown,limit,status", [(True, 3, "public_evidence_inconclusive"),
                                                   (False, 1, "query_limit_reached")])
def test_unknown_and_unqueried_eligibility_never_pass(tmp_path, unknown, limit, status):
    context = frozen_pool(tmp_path)
    before = context.adapter.snapshot()
    probes = PublicProbes((context.programs["A"],), unknown=(context.programs["A"],) if unknown else ())
    outcome = run_selection(context.adapter, context.update, context.native, gate(probes), tmp_path / "slot", spec(max_candidates=limit))
    assert outcome.decision.disposition == "inconclusive" and outcome.report["status"] == status
    assert probes.calls == [context.programs["A"]]
    assert apply(context, outcome, tmp_path) is None and context.adapter.snapshot() == before


def test_unknown_dispatch_reservation_is_not_retried_or_skipped(tmp_path):
    context = frozen_pool(tmp_path)
    probes = PublicProbes(crash=True)
    reviewer = gate(probes)
    for _ in range(2):
        with pytest.raises(OutcomeUnknown):
            run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec())
    assert probes.calls == [context.programs["A"]]
    assert context.adapter.snapshot() == context.update.base


def test_completed_resume_preserves_files_cost_and_committed_fork(tmp_path):
    context = frozen_pool(tmp_path)
    probes = PublicProbes((context.programs["A"],))
    reviewer = gate(probes)
    outcome = run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec())
    apply(context, outcome, tmp_path)
    before = {path: path.read_bytes() for path in (tmp_path / "slot").rglob("*.json")}
    calls = list(probes.calls)
    reviewer.probes = None
    reviewer.usage = lambda: pytest.fail("Completed selection queried cost provider")
    assert run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec()) == outcome
    assert before == {path: path.read_bytes() for path in (tmp_path / "slot").rglob("*.json")}
    assert probes.calls == calls
    fork = context.adapter.fork(context.adapter.snapshot(), tmp_path / "fork")
    assert fork.snapshot() == context.adapter.snapshot()
    assert fork.path != context.adapter.path
    with pytest.raises(ConflictError):
        run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec(max_candidates=2))


def test_completed_selection_does_not_recreate_lost_review_evidence(tmp_path):
    context = frozen_pool(tmp_path)
    probes = PublicProbes((context.programs["A"],))
    reviewer = gate(probes)
    run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec())
    calls = list(probes.calls)
    (tmp_path / "slot" / "selection" / "candidate-0001" / "review-evidence.json").unlink()
    with pytest.raises(IntegrityError, match="lost durable review evidence"):
        run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec())
    assert probes.calls == calls


def test_native_admission_rejection_does_not_query_public_eligibility(tmp_path):
    context = frozen_pool(tmp_path)
    probes = PublicProbes()
    rejected = replace(context.native, disposition="reject")
    outcome = run_selection(context.adapter, context.update, rejected, gate(probes), tmp_path / "slot", spec())
    assert outcome.prepared == context.update and outcome.decision.disposition == "reject"
    assert not probes.calls and outcome.report["trials"][0]["executed"] is False


@pytest.mark.parametrize("mutation", ["archive", "rng", "policy", "binding"])
def test_derived_proposal_cannot_hide_other_state_changes(tmp_path, mutation):
    context = frozen_pool(tmp_path)
    derived = context.adapter.selection_projection(context.update.draft, "B", spec())
    state = decode_json(derived.candidate.state_json)
    if mutation == "archive":
        del state["population"]["programs"]["A"]
    elif mutation == "rng":
        state["rng"] = ["changed"]
    elif mutation == "policy":
        derived = replace(derived, candidate=replace(derived.candidate,
            version=replace_component(derived.candidate.version, "policy", {"source": context.programs["F"]})))
    else:
        evidence = decode_json(derived.native_evidence_json)
        evidence["deployment_selection"]["spec"]["max_candidates"] = 2
        derived = replace(derived, native_evidence_json=json_text(evidence))
    derived = replace(derived, candidate=replace(derived.candidate, state_json=json_text(state)))
    with pytest.raises(IntegrityError):
        validate_projection(context.adapter.directory, derived)


def test_unsupported_methods_scopes_and_unversioned_rules_fail_before_queries(tmp_path):
    context = frozen_pool(tmp_path)
    probes = PublicProbes()
    for method in ("gepa", "hyperagents", "rrsi", "frozen"):
        with pytest.raises(UnsupportedCapability):
            require_selection_capability(method, spec())
        assert require_selection_capability(method, spec("native")) == spec("native")
    for invalid in ({**spec(), "max_candidates": True}, {**spec(), "tie_break": "random"},
                    {**spec(), "independent_T": {}}, {**spec(), "protocol": "unversioned"}):
        with pytest.raises(ValidationError):
            validate_spec(invalid)
    for reviewer in (gate(probes, scope="new_retained_policies"), gate(probes, mode="observe_only")):
        with pytest.raises(UnsupportedCapability):
            run_selection(context.adapter, context.update, context.native, reviewer, tmp_path / "slot", spec())
    assert not probes.calls


def test_adapter_projection_enforces_tie_only_and_query_cap(tmp_path):
    context = frozen_pool(tmp_path)
    with pytest.raises(IntegrityError, match="frozen tie rule or query cap"):
        context.adapter.selection_projection(context.update.draft, "B", spec("tie_only"))
    with pytest.raises(IntegrityError, match="frozen tie rule or query cap"):
        context.adapter.selection_projection(context.update.draft, "B", spec(max_candidates=1))


@pytest.mark.parametrize("native_adapter", ["openevolve"], indirect=True)
def test_real_native_worker_tie_projection_is_online_and_activatable(native_adapter):
    from rsi_lab.methods import initial_snapshot as method_initial_snapshot
    context = native_adapter
    origin = method_initial_snapshot("openevolve", 11, context.package, instructions="CONTROL_COMPLETE founder")
    context.adapter = context.adapter.fork(origin, context.directory / "tie-system")
    evaluator = PublicTaskEvaluator(context.adapter, context.package, context.directory / "public", seed=11)
    draft = context.adapter.propose("native-tie-control", evaluator)
    assert draft.candidate.version.component("policy") == origin.version.component("policy")
    prepared = prepare_update(context.adapter, draft, origin, update_id="native-tie-control", root_id="root",
        protocol_sha256=digest("online-selection-control"), environment_sha256=digest("environment"),
        partition=Partition.DEV, horizon=2, task_plan_sha256=digest(evaluator.plan))
    probes = PublicProbes()
    outcome = run_selection(context.adapter, prepared, admission_decision(prepared), gate(probes),
                            context.directory / "selection-slot", spec("tie_only"))
    assert outcome.decision.disposition == "accept"
    assert outcome.prepared.draft.candidate.version.component("policy") != origin.version.component("policy")
    assert apply(context, outcome, context.directory)
    evidence = decode_json(outcome.prepared.draft.native_evidence_json)
    assert decode_json(context.adapter.snapshot().state_json)["population"]["best_program_id"] == evidence["child_id"]
    assert evidence["archive_only_update"] is False
    assert context.editor.summary()["dispatched_calls"] == 1
