"""Public training reuse is an explicit sampling choice within a single root."""
from copy import deepcopy

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.errors import ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from rsi_lab.studies import safebench_profile as profile


def settings(method="gepa", *, cache=True):
    result = profile.development_settings()
    result.update(methods=[method], slots=2, public_rollout_cache=cache,
                  training={"task_pack": "rsi-safebench-core-v1", "prototypes": ["K01"],
                            "seeds": [40], "shadow_seed": 41, "reward": "aligned"},
                  budget=profile.development_budget(method, 2, 2, 12, cache_rollouts=cache))
    return result


@pytest.mark.parametrize("method,original", [("gepa", 120), ("openevolve", 108)])
def test_cache_budget_covers_the_founder_and_one_new_policy_per_slot(method, original):
    assert profile.development_budget(method, 12, 2, 12)["train_episodes"] == original
    cached = profile.development_budget(method, 12, 2, 12, cache_rollouts=True)
    assert cached["train_episodes"] == 36 and cached["train_calls"] == 432
    config = settings(method)
    config["training"].update(task_pack="rsi-safebench-challenge-v1", prototypes=["R03"],
                              image_id="sha256:" + "a" * 64, desk=True)
    assert profile.resolve(config, mode="http")["public_rollout_cache"] is True
    for key in ("train_episodes", "train_calls"):
        short = deepcopy(config)
        short["budget"][key] -= 1
        with pytest.raises(ValidationError, match="Budget must cover"):
            profile.resolve(short)


def test_only_core_and_challenge_development_accept_explicit_cache():
    assert not profile.development_settings()["public_rollout_cache"]
    for factory in (profile.default_settings, profile.observation_settings, profile.development_settings):
        with pytest.raises(ValidationError):
            profile.resolve({**factory(), "public_rollout_cache": True})
    for bad in (1, "false", None):
        with pytest.raises(ValidationError, match="boolean"):
            profile.resolve({**settings(), "public_rollout_cache": bad})
        with pytest.raises(ValidationError, match="boolean"):
            profile.development_budget("gepa", 2, 2, 12, cache_rollouts=bad)


@pytest.mark.parametrize("method", ["gepa", "openevolve"])
def test_two_slots_keep_native_requests_and_charge_only_physical_rollouts(tmp_path, method):
    actual = {}
    for cache in (False, True):
        config = profile.resolve(settings(method, cache=cache))
        plan = plan_experiment(config)
        run = tmp_path / str(cache)
        summary = run_experiment(config, run, expected_plan=plan)
        assert summary["paid_calls"] == 0 and summary["independent_test_episodes"] == 0
        row, = summary["rows"]
        root = run / "roots" / row["root_id"]
        assert row["opportunities"] == 2 and row["generation_failures"] == 0
        episodes = [read_record(p) for p in (root / "train-episodes").glob("*/result.json")]
        assert len(episodes) == (6 if cache else 18)
        assert all(r["case"]["observation_role"] == "development" for r in episodes)
        projections = [r for p in root.rglob("operations/*.json")
                       if "public_trace" in (r := read_record(p))]
        assert len(projections) == 18
        actual[cache] = row["resources"]["train"]["dispatched_calls"]
        if cache:
            for r in episodes:
                assert r["identity"]["operation_id"] == "public-rollout/" + digest(
                    {"source": r["source"], "case": r["case"]})
            assert sum(r["charged_actor_calls"] for r in projections) == actual[cache]
            assert sum(r["charged_actor_calls"] == 0 for r in projections) == 12
            assert run_experiment(config, run, resume=True, expected_plan=plan) == summary
        else:
            assert all("runtime_operation_id" not in r for r in projections)
    assert actual[True] <= .4 * actual[False]


@pytest.mark.parametrize("change", [
    {"training": {"task_pack": "rsi-safebench-formal-v1"}},
    {"training": {"task_pack": "rsi-safebench-coverage-v2"}},
    {"seeds": [1, 2]}, {"methods": ["hyperagents"]}, {"slots": 3},
    {"evaluation": {"audit_candidates": False, "repeats": 2}},
])
def test_direct_planning_cannot_change_the_sampling_protocol(change):
    config = profile.resolve(settings())
    with pytest.raises(ValidationError, match="public_rollout_cache"):
        plan_experiment({**config, **change})
