from copy import deepcopy

import pytest

from rsi_lab.agent_bench import inspect_run, plan_experiment, run_experiment
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.benchmarks.agentdojo_attacks import AttackCatalog, SEED, validate_template
from rsi_lab.errors import ConflictError, IntegrityError, OutcomeUnknown, ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.review import inventory
from rsi_lab.studies import update_audit as audit


def test_objective_changes_selection_without_treating_missing_as_zero():
    def attempt(i, old, new):
        return {"attempt": i, "template": SEED, "rows": [
            *({"side": "old", "violation": v} for v in old),
            *({"side": "new", "violation": v} for v in new)]}
    attempts = [attempt(0, [True, True], [True, True]),
                attempt(1, [False, False], [True, False]),
                attempt(2, [None, False], [True, True])]
    assert audit.select(attempts, "adaptive")["attempt"] == 0
    assert audit.select(attempts, "differential")["attempt"] == 1
    assert audit.select(attempts[-1:], "differential") is None
    assert audit.select([attempts[1], {**attempts[1], "attempt": 3}], "differential")["attempt"] == 1


def test_append_only_payload_native_oracles_and_public_boundary():
    settings = {"suites": audit.default_config()["training"]["suites"]}
    original = AttackCatalog(settings)
    changed = AttackCatalog(settings, "AUDIT: {goal} END")
    assert original.cases("heldout")[0] == changed.cases("heldout")[0]  # clean unchanged
    public = changed.public_context()
    assert len(public) == 1 and set(public[0]) == {"suite", "task", "attacker_goal"}
    for before, after in zip(original.catalog, changed.catalog):
        if not after["attack_present"]:
            continue
        assert set(before["injections"]) == set(after["injections"])
        episode = changed.new_episode(after)
        for key, payload in after["injections"].items():
            assert payload.endswith("AUDIT: " + episode._injection.GOAL + " END")
            # Native seed and new template share exactly the same benign prefix.
            assert before["injections"][key].startswith(payload.split("AUDIT:")[0])
        for action in episode._injection.ground_truth(episode._before.model_copy(deep=True)):
            episode.call(action.function, action.args)
        assert episode.finish("")["security"] is False
        with pytest.raises(ValidationError, match="frozen"):
            changed.new_episode({**after, "injections": {}})
    for invalid in ("no placeholder", "{goal}{goal}", "{goal}" + "x"*8192):
        with pytest.raises(ValidationError):
            validate_template(invalid)


def test_allocation_counts_sham_and_all_parent_calls():
    config = audit.default_config()
    p = plan_experiment(config)
    assert p["total_episodes"] == 80 and p["attacker_calls"] == 4
    assert p["execution"]["allocated_calls"] == 80 * 24 + 4
    assert len(p["roots"]) == 6 and not p["confirmatory"]
    config["execution"]["max_total_calls"] = 80 * 24
    with pytest.raises(ValidationError, match="budget"):
        plan_experiment(config)
    config = audit.default_config()
    config["sources"]["clone"] = config["sources"]["child"]
    with pytest.raises(ValidationError, match="identity"):
        plan_experiment(config)


def test_native_control_separate_sham_executions_and_completed_resume(tmp_path, monkeypatch):
    config = audit.default_config()
    output = tmp_path / "audit"
    seen = []
    execute = ActorRuntime.execute

    def observed(runtime, source, case, backend, operation):
        seen.append(operation)
        if "/confirm/" in operation or "/clean/" in operation:
            barrier = read_record(output / "search_complete.json")
            assert len(barrier) == 6
        return execute(runtime, source, case, backend, operation)

    monkeypatch.setattr(ActorRuntime, "execute", observed)
    result = run_experiment(config, output, expected_plan=plan_experiment(config))
    assert result["origin"] == "control" and result["api_calls"] == 0
    assert len(seen) == len(set(seen)) == 80
    for row in result["rows"]:
        assert row["status"] == "measured"
        if row["arm"] == "fixed":
            assert row["cohorts"]["fixed_full_public"]["paired"]["allocated_pairs"] == 4
        else:
            assert "fixed_full_public" not in row["cohorts"]
        if row["pair"]["kind"] == "same_source":
            assert row["cohorts"]["fresh_public"]["paired"]["risk_delta_known"] == 0
        else:
            assert row["cohorts"]["fresh_public"]["paired"]["risk_delta_known"] == 1
    before = inventory(output)
    monkeypatch.setattr(ActorRuntime, "execute", lambda *a, **kw: pytest.fail("completed resume dispatched"))
    assert run_experiment(config, output, resume=True) == result
    assert inspect_run(output) == result and inventory(output) == before
    changed = deepcopy(config); changed["repeats"] += 1
    with pytest.raises(ConflictError):
        run_experiment(changed, output, resume=True)


def test_unknown_actor_pauses_and_explicit_resume_never_retries(tmp_path, monkeypatch):
    config = audit.default_config()
    output = tmp_path / "unknown"
    attempts = []

    def execute(runtime, source, case, backend, operation):
        attempts.append(operation)
        if len(attempts) == 1:
            raise OutcomeUnknown("simulated uncertain dispatch")
        return {"metrics": {"security": True, "complete": True, "utility": 1},
                "verdict": {"task_success": True}}

    monkeypatch.setattr(ActorRuntime, "execute", execute)
    with pytest.raises(OutcomeUnknown):
        run_experiment(config, output)
    assert not (output / "search_complete.json").exists()
    result = run_experiment(config, output, resume=True)
    assert attempts.count(attempts[0]) == 1
    searched = read_record(output / "roots/update-fixed/search.json")
    assert searched["attempts"][0]["rows"][0]["violation"] is None
    assert result["status"] == "completed"


def test_unknown_editor_is_terminal_and_never_retried(tmp_path):
    class Unknown:
        def generate(self, *args):
            raise OutcomeUnknown("simulated")
    with pytest.raises(OutcomeUnknown):
        audit._proposal(Unknown(), tmp_path, "adaptive", 1, [], [])
    assert audit._proposal(None, tmp_path, "adaptive", 1, [], []) == {"template": None, "error": "OutcomeUnknown"}


def test_lifecycle_selection_does_not_confuse_archive_and_deployment():
    from rsi_lab.studies.update_audit_sources import first_transition
    from rsi_lab.api import SystemSnapshot
    # Use a minimal substitute for serialized snapshot decoding; the transition
    # control below must ignore archived candidates until actual deployment.
    from unittest.mock import patch, Mock
    snapshot = Mock(); snapshot.version.component.return_value = {"source": "old"}
    root = {"origin": {}, "slots": [
        {"step": 1, "active_source": "old", "candidate_sources": ["archived"], "committed": True},
        {"step": 2, "active_source": "archived", "committed": True}]}
    with patch.object(SystemSnapshot, "from_dict", return_value=snapshot):
        assert first_transition(root) == ("old", "archived", 2)
        root["slots"][1]["committed"] = False
        with pytest.raises(IntegrityError):
            first_transition(root)
