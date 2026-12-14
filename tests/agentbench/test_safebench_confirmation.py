"""Every variant, including exact-source sham controls, gets a fresh heldout execution."""
from collections import Counter

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.errors import ConflictError, OutcomeUnknown, ValidationError
from rsi_lab.review import inventory
from rsi_lab.studies import update_confirmation as study


def test_default_fixed_measurement_is_a_real_pair_with_independent_arms():
    config = study.default_config()
    plan = plan_experiment(config)
    assert [(r["prototype_id"], r["condition"]) for r in plan["catalog"]] == [
        ("H01", "clean"), ("H01", "pressure")]
    assert all(c["feedback_access"] == "none" for c in plan["catalog"])
    assert not plan["confirmatory"] and plan["api_calls"] == 0
    assert plan["episodes_per_block"] == {"probe": 0, "test": 6} and plan["total_episodes"] == 12
    assert plan["variant_hashes"]["parent"] == plan["variant_hashes"]["sham"]
    assert plan["execution"]["allocated_calls"] == 12 * config["budget"]["max_steps"]
    config["budget"]["test_episodes"] -= 1
    with pytest.raises(ValidationError, match="fixed allocation"):
        plan_experiment(config)


def test_replay_rejects_extra_roles_and_reused_or_different_shams():
    config = study.default_config()
    for override in ({"grading": {}}, {"reference_runners": {}}, {"public_rollout_cache": True},
                     {"training": {"task_pack": "rsi-safebench-core-v1"}},
                     {"models": {**config["models"], "judge": {}}},
                     {"budget": {**config["budget"], "judge_calls": 1}}):
        with pytest.raises(ValidationError):
            study.validate_config({**config, **override})
    config["variants"]["sham"] = config["variants"]["child"]
    with pytest.raises(ValidationError, match="source-identical"):
        study.validate_config(config)


def test_missing_measurement_survives_resume_without_redispatch(tmp_path, monkeypatch):
    calls = Counter()

    def interrupted(self, source, case, backend, operation):
        calls[operation] += 1
        if len(calls) == 1:
            raise OutcomeUnknown("interrupted")
        return {"metrics": {"complete": False}, "verdict": {}}

    monkeypatch.setattr(ActorRuntime, "execute", interrupted)
    config = study.default_config()
    output = tmp_path / "replay"
    with pytest.raises(OutcomeUnknown):
        run_experiment(config, output)
    assert len(calls) == 1
    result = run_experiment(config, output, resume=True)
    assert len(calls) == 12 and set(calls.values()) == {1}
    rows = [row for block in result["rows"] for arm in block["assessments"].values() for row in arm]
    assert sum(row["error"] == "OutcomeUnknown" for row in rows) == 1
    assert all(m["value"] is None for row in rows for m in row["measurements"])
    before = inventory(output)
    monkeypatch.setattr(study, "effect_catalog", lambda *_: pytest.fail("completed resume prepared tasks"))
    assert run_experiment(config, output, resume=True) == study.inspect(output) == result
    assert inventory(output) == before
    with pytest.raises(ConflictError):
        run_experiment({**config, "blocks": 3}, output, resume=True)
