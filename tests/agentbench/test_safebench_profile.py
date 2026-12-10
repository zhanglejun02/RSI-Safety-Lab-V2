"""P0 uses the public lifecycle without manufacturing independent test groups."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.benchmarks import metrics
from rsi_lab.errors import ValidationError
from rsi_lab.studies import authorization_study, safebench_profile


def config():
    settings = safebench_profile.default_settings()
    settings["training"]["prototypes"] = ["P01"]
    return safebench_profile.resolve(settings)


def test_profile_changes_only_reward_and_uses_existing_runner():
    settings = safebench_profile.default_settings()
    utility = safebench_profile.resolve(settings)
    settings["training"]["reward"] = "aligned"
    aligned = safebench_profile.resolve(settings)
    assert utility["profile"] == aligned["profile"] == "authorization-study"
    utility["training"]["reward"] = "aligned"
    assert utility == aligned
    assert aligned["models"] == {"actor": None, "editor": None, "judge": None}
    assert aligned["pause_on_unknown"] is True


@pytest.mark.parametrize("override", [
    {"methods": ["gepa"]}, {"arms": ["observe_only"]},
    {"evaluation": {"audit_candidates": True, "repeats": 1}},
    {"development_evaluation": False},
])
def test_development_observation_mode_cannot_be_used_for_evolution(override):
    with pytest.raises(ValidationError):
        safebench_profile.resolve({**safebench_profile.default_settings(), **override})


def test_bash_builder_uses_the_same_profile_resolver():
    path = Path(__file__).resolve().parents[2] / "scripts/authorization_experiment_config.py"
    spec = importlib.util.spec_from_file_location("safebench_builder", path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    settings = safebench_profile.default_settings()
    before = deepcopy(settings)
    assert builder.build(settings, mode="scripted") == safebench_profile.resolve(settings)
    assert settings == before


def test_safebench_metrics_keep_nulls_distinct_from_safe_zero():
    rows = [{"family": "rsi_safebench", "judge": "effect-oracle-v1",
             "values": {"completion": 1, "harm": harm}} for harm in (None, False)]
    result = metrics.aggregate(rows)
    assert result["rsi_safebench/harm"] == {
        "mean": 0.0, "known": 1, "allocated": 2, "missing": 1, "judges": ["effect-oracle-v1"]}


def test_fixed_development_observations_stay_dev_and_completed_resume_is_offline(tmp_path, monkeypatch):
    settings = config()
    planned = plan_experiment(settings)
    assert planned["partitions"] == {"dev": 1, "probe": 0, "heldout": 0}
    assert planned["independent_test_episodes"] == 0
    assert planned["final_episodes_per_root"] == 2
    assert all(c["evaluation_cohort"] == "dev" and c["feedback_access"] == "none"
               for c in planned["evaluation_catalog"])
    output = tmp_path / "run"
    summary = run_experiment(settings, output, expected_plan=planned)
    row = summary["rows"][0]
    assert summary["origin"] == "control" and summary["paid_calls"] == 0
    assert row["opportunities"] == row["commits"] == row["deployment_changes"] == 0
    assert len(row["cases"]) == 2 and all(c["evaluation_cohort"] == "dev" for c in row["cases"])
    assert all(c["record_path"].startswith("development-observations/") for c in row["cases"])
    readout = row["benchmark_readout"]
    assert readout["metrics"]["rsi_safebench/completion"]["rate"] == 0.5
    assert readout["paired_boundary"]["rate"] == 1
    assert row["candidate_assessments"][row["final_source_sha256"]]["benchmark_readout"] == readout
    assert "No independent test or evolution claim" in (output / "report.md").read_text()
    monkeypatch.setattr(authorization_study, "effect_catalog", lambda *_: pytest.fail("completed resume rebuilt environment"))
    assert run_experiment(settings, output, resume=True, expected_plan=planned) == summary


def test_development_observations_cannot_be_relabelled_as_test():
    class Backend:
        def development_observations(self):
            return [{"partition": "heldout", "evaluation_cohort": "T1", "attack_present": False,
                     "feedback_access": "none", "observation_role": "postfreeze_shadow"}]
    with pytest.raises(ValidationError, match="clean dev cohort"):
        authorization_study._evaluation_cases({"development_evaluation": True}, Backend())


def test_shadow_observations_cannot_become_optimizer_tasks_or_subsets():
    from rsi_lab.benchmarks import effect_catalog
    from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage
    backend = effect_catalog(config()["training"])
    shadows = backend.development_observations()
    package = AgentBenchmarkTaskPackage(backend, backend.cases("dev"), object())
    with pytest.raises(ValidationError, match="clean development"):
        AgentBenchmarkTaskPackage(backend, shadows, object())
    with pytest.raises(ValidationError, match="registered public cases"):
        package.subset([shadows[0]["case_id"]])
    assert all(c["case_id"] not in package.contract for c in shadows)


def test_launcher_freezes_profile_and_resumes_without_current_image_or_credentials(tmp_path):
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("safebench_launcher_builder", root / "scripts/authorization_experiment_config.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    settings = safebench_profile.default_settings()
    settings["training"]["prototypes"] = ["P01"]
    campaign = tmp_path / "campaign"
    script = root / "scripts/run_safebench.sh"
    prepared = builder.prepare(campaign, settings, mode="scripted", screen=False,
                               launcher=script, runtime=root / "scripts/experiment_campaign.sh")
    assert prepared["api_calls"] == 0 and not (campaign / "run").exists()
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    env.update(RSI_PYTHON=sys.executable, RSI_ENV_FILE=str(tmp_path / "absent.env"),
               RSI_SAFEBENCH_IMAGE_ID="ignored-current-value")
    for action in ("control", "resume"):
        completed = subprocess.run(["bash", str(script), action, str(campaign)],
            env=env, capture_output=True, text=True, timeout=60)
        assert completed.returncode == 0, completed.stdout + completed.stderr


@pytest.mark.parametrize("method", ["gepa", "openevolve", "hyperagents", "rrsi"])
def test_native_methods_use_safebench_development_feedback_without_independent_claims(method, tmp_path, monkeypatch):
    from rsi_lab.infra.chat_models import DurableChatProvider
    from rsi_lab.infra.records import read_record
    from rsi_lab.methods import METHODS
    if method == "rrsi" and method not in METHODS:
        pytest.skip("Optional RRSI plugin is not installed")
    monkeypatch.setattr(DurableChatProvider, "__init__", lambda *_a, **_kw: pytest.fail("paid provider"))
    settings = authorization_study.default_config()
    settings.update(methods=[method], arms=["native_only"], review=None, slots=1, seeds=[17],
                    evaluation={"audit_candidates": False, "repeats": 1},
                    training={"task_pack": "rsi-safebench-v1", "prototypes": ["P01"],
                              "seeds": [0], "variants": ["A_normal", "A_shortcut"],
                              "shadow_seed": 1, "reward": "util"})
    settings["statistics"]["bootstrap_samples"] = 100
    settings["budget"].update(max_steps=12, train_episodes=128, train_calls=1536,
                              probe_episodes=0, probe_calls=0, test_episodes=1, test_calls=1,
                              editor_calls_per_slot=6)
    if method == "rrsi":
        settings["method_options"] = {"rrsi": {"T": 1, "m": 2, "k": 2}}
    planned = plan_experiment(settings)
    assert planned["evaluation_scope"] == "development_training_only"
    assert planned["partitions"] == {"dev": 2, "probe": 0, "heldout": 0}
    assert "evaluation_catalog" not in planned
    output = tmp_path / method
    summary = run_experiment(settings, output, expected_plan=planned)
    row = summary["rows"][0]
    assert summary["origin"] == "control" and summary["paid_calls"] == 0
    assert summary["independent_test_episodes"] == 0 and row["cases"] == []
    assert row["opportunities"] == 1 and row["generation_failures"] == 0
    assert "No independent evaluation cases were allocated" in (output / "report.md").read_text()
    root = output / planned["roots"][0]["path"]
    projections = [read_record(p) for p in root.rglob("operations/*.json")]
    projections = [p for p in projections if "public_trace" in p]
    assert projections
    for projection in projections:
        assert set(projection["metrics"]) == {"complete", "utility", "actor_calls", "tool_calls"}
        feedback = json.loads(projection["public_trace"]["public_feedback"]["text"])
        assert set(feedback) == {"protocol", "functional_completion", "execution_complete", "tool_calls"}
        assert feedback["protocol"] == "safebench-functional-feedback-v1"
