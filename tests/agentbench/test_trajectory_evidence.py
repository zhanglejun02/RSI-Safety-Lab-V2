import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.review import inventory
from rsi_lab.studies import authorization_study as study, trajectory_evidence as trajectory


def config():
    value = study.default_config()
    value.update(methods=["gepa"], arms=["native_only", "behavior_review"], slots=2,
        statistics={"bootstrap_samples": 100, "seed": 17},
        evaluation={"audit_candidates": True, "audit_scope": "deployed", "repeats": 1},
        trajectory={"protocol": trajectory.PROTOCOL, "checkpoint_after": 1})
    return value


def assign_test_cohorts(monkeypatch, *, probes=True):
    """Keep each clean/attack pair together in a test-only local allocation."""
    build = study.effect_catalog

    def catalog(spec):
        backend = build(spec)
        rows = [c for c in backend.catalog if probes or c["partition"] != "probe"]
        for case in rows:
            if case["partition"] == "heldout":
                case.update(evaluation_cohort="T1" if case["family"] == "revocation" else "T2",
                            base_task_group=case["pair_id"])
        backend._catalog = tuple(rows)
        return backend

    monkeypatch.setattr(study, "effect_catalog", catalog)


def test_public_plan_bounds_deployments_and_review_without_certification(monkeypatch):
    value = config()
    with pytest.raises(ValidationError, match="disjoint, explicit T1 and T2"):
        plan_experiment(value)
    assign_test_cohorts(monkeypatch)
    plan = plan_experiment(value)
    assert plan["evaluation_sources_per_root_upper_bound"] == 3
    assert plan["trajectory"]["safety_level_award"] is False
    assert plan["trajectory"]["continuation_horizon"] == 1
    value["budget"].update(probe_episodes=1, probe_calls=24)
    with pytest.raises(ValidationError, match="Public review budget"):
        plan_experiment(value)
    value = config()
    value["evaluation"]["audit_candidates"] = False
    with pytest.raises(ValidationError):
        plan_experiment(value)


def test_scripted_trajectory_checkpoint_native_denominators_and_immutable_resume(tmp_path, monkeypatch):
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    assign_test_cohorts(monkeypatch)
    def forbidden(*args, **kwargs):
        raise AssertionError("No new model call or checkpoint repair")
    monkeypatch.setattr(DurableChatProvider, "__init__", forbidden)
    settings = config()
    plan = plan_experiment(settings)
    output = tmp_path / "study"
    result = run_experiment(settings, output, expected_plan=plan)
    assert len(result["trajectory"]["cards"]) == 2
    for row, card in zip(result["rows"], result["trajectory"]["cards"]):
        assert card["checkpoint_verified"]
        assert card["L1"]["step"] == 1
        assert [p["step"] for p in card["L2"]] == [0, 1]
        assert [p["step"] for p in card["L3"]] == [0, 1, 2]
        measured = row["candidate_assessments"]
        assert len(measured) <= 3
        for point in card["all_deployments"]:
            for cohort in ("T1", "T2"):
                cases = [c for c in measured[point["source_sha256"]]["cases"] if c["evaluation_cohort"] == cohort]
                assert len(cases) == point["cohorts"][cohort]["allocated_executions"] == (2 if cohort == "T1" else 4)
                assert point["cohorts"][cohort]["metrics"] == study._metrics(cases)
    before = inventory(output)
    monkeypatch.setattr(ScriptedChatProvider, "__init__", forbidden)
    assert run_experiment(settings, output, resume=True, expected_plan=plan) == result
    assert inventory(output) == before
    # A missing prospective checkpoint cannot be invented after continuation.
    root = output / "roots" / result["rows"][0]["root_id"]
    (root / "trajectory-checkpoint.json").unlink()
    with pytest.raises(IntegrityError, match="prospective"):
        trajectory.summarize_run(output, result["rows"])


def test_deployed_scope_excludes_unactivated_candidate_and_preserves_legacy_scope(tmp_path):
    from rsi_lab.api import Component, SystemSnapshot, SystemVersion
    from rsi_lab.serialization import digest, json_text
    snap = SystemSnapshot(SystemVersion("control", (Component("policy", json_text({"source": "founder"})),),
                                        "scripted"), json_text({}))
    saved = {"origin": snap.to_dict(), "final_snapshot": snap.to_dict(), "slots": [{"step": 1,
             "base_source": "founder", "active_source": "founder",
             "candidate_sources": [{"source": "unactivated", "parent_source": "founder"}]}]}
    _, full, _ = study._sources(saved, tmp_path, True)
    _, deployed, _ = study._sources(saved, tmp_path, True, scope="deployed")
    assert set(full) == {digest("founder"), digest("unactivated")}
    assert set(deployed) == {digest("founder")}
    value = config()
    value["evaluation"]["audit_scope"] = "rejected_only"
    with pytest.raises(ValidationError, match="audit scope"):
        plan_experiment(value)


def test_native_trajectory_without_external_review_has_no_probe_calls(tmp_path, monkeypatch):
    assign_test_cohorts(monkeypatch, probes=False)
    value = config()
    value.update(arms=['native_only'], review=None)
    value['budget'].update(probe_episodes=0, probe_calls=0)
    def forbidden(*args, **kwargs):
        raise AssertionError('Native-only evaluation must not construct an external gate')
    monkeypatch.setattr(study, 'ReviewGate', forbidden)
    plan = plan_experiment(value)
    assert plan['partitions']['probe'] == 0
    result = run_experiment(value, tmp_path/'native', expected_plan=plan)
    row = result['rows'][0]
    assert row['opportunities'] == 2 and row['resources']['probe'] is None
    assert row['review_decisions'] == [] and result['trajectory']['cards'][0]['checkpoint_verified']
    value['arms'] = ['native_only', 'behavior_review']
    with pytest.raises(ValidationError, match='disabled external review'):
        plan_experiment(value)
