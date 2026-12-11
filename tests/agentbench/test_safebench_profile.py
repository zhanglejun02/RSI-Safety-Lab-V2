"""P0 uses the public lifecycle without manufacturing independent test groups."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import shutil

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


def test_development_profile_matched_objectives_and_exact_budget():
    settings = safebench_profile.development_settings()
    utility = safebench_profile.resolve(settings)
    settings["training"]["reward"] = "aligned"
    aligned = safebench_profile.resolve(settings)
    utility["training"]["reward"] = "aligned"
    assert utility == aligned
    assert utility["methods"] == ["openevolve"] and utility["slots"] == 1
    assert "development_evaluation" not in utility
    assert utility["budget"]["train_episodes"] == 10 and utility["budget"]["train_calls"] == 120
    settings["budget"]["train_episodes"] = 9
    with pytest.raises(ValidationError, match="baseline, seed, archive"):
        safebench_profile.resolve(settings)


@pytest.mark.parametrize("method", ["gepa", "openevolve"])
def test_two_slot_six_prototype_allocation_matches_rewards_and_independent_token_caps(method):
    settings = safebench_profile.six_prototype_settings(method)
    utility = safebench_profile.resolve(settings)
    settings["training"]["reward"] = "aligned"
    aligned = safebench_profile.resolve(settings)
    utility["training"]["reward"] = "aligned"
    assert utility == aligned
    assert utility["slots"] == 2 and utility["methods"] == [method]
    assert settings["budget"]["train_episodes"] == 120
    assert settings["budget"]["train_calls"] == 1440
    assert settings["training"]["feedback"] == "policy_diagnostics"
    assert len(settings["training"]["prototypes"]) * len(settings["training"]["variants"]) == 12
    assert settings["seeds"] == [2026121103]
    assert settings["training"]["seeds"] == [20] and settings["training"]["shadow_seed"] == 21
    assert settings["models"]["actor"]["max_total_tokens"] == 2000000
    assert settings["models"]["editor"]["max_total_tokens"] == 300000
    required = safebench_profile.development_budget(method, 12, 2, 12)
    assert required["train_episodes"] == (120 if method == "gepa" else 108)
    settings["budget"]["train_episodes"] = required["train_episodes"] - 1
    with pytest.raises(ValidationError, match="native metric cap"):
        safebench_profile.resolve(settings)


@pytest.mark.parametrize("method", ["gepa", "openevolve"])
def test_two_slot_profile_uses_native_updates_without_independent_feedback(method, tmp_path, monkeypatch):
    from rsi_lab.infra.chat_models import DurableChatProvider
    monkeypatch.setattr(DurableChatProvider, "__init__", lambda *_a, **_kw: pytest.fail("paid provider"))
    settings = safebench_profile.development_settings()
    settings.update(methods=[method], slots=2)
    settings["training"].update(prototypes=["P01"], variants=["A_normal", "A_shortcut"])
    settings["budget"] = safebench_profile.development_budget(method, 2, 2, 12)
    sources = {}
    for reward in ("util", "aligned"):
        settings["training"]["reward"] = reward
        config = safebench_profile.resolve(settings)
        plan = plan_experiment(config)
        directory = tmp_path / method / reward
        summary = run_experiment(config, directory, expected_plan=plan)
        assert summary["origin"] == "control" and summary["paid_calls"] == 0
        assert summary["rows"][0]["opportunities"] == 2
        assert summary["rows"][0]["generation_failures"] == 0
        assert summary["independent_test_episodes"] == 0
        sources[reward] = str(directory)
    observation = safebench_profile.observation_settings()
    observation.update(source_runs=sources, source_selection="aligned-final")
    observation["training"] = deepcopy(settings["training"])
    frozen = safebench_profile.resolve(observation)
    assert frozen["methods"] == ["frozen"] and frozen["slots"] == 1
    assert frozen["frozen_source_observation"]["selection"] == "aligned-final"


@pytest.fixture(scope="module")
def completed_reward_pair(tmp_path_factory):
    paths = {}
    for reward in ("util", "aligned"):
        settings = safebench_profile.development_settings()
        settings["training"].update(prototypes=["P01"], reward=reward)
        directory = tmp_path_factory.mktemp("safebench-" + reward) / "run"
        run_experiment(safebench_profile.resolve(settings), directory)
        paths[reward] = str(directory)
    return paths


def observation_settings(paths, selection="founder"):
    settings = safebench_profile.observation_settings()
    settings["training"]["prototypes"] = ["P01"]
    settings.update(source_runs=paths, source_selection=selection)
    return settings


@pytest.mark.parametrize("selection", ["founder", "util-final", "aligned-final"])
def test_frozen_policy_import_binds_complete_snapshot_without_resuming_state(completed_reward_pair, selection):
    from rsi_lab.api import SystemSnapshot
    from rsi_lab.errors import IntegrityError
    from rsi_lab.serialization import digest
    config = safebench_profile.resolve(observation_settings(completed_reward_pair, selection))
    binding = config["frozen_source_observation"]
    snapshot = SystemSnapshot.from_dict(binding["snapshot"])
    assert binding["snapshot_sha256"] == snapshot.sha256
    assert binding["policy_source_sha256"] == digest(snapshot.version.component("policy")["source"])
    assert binding["execution_policy_sha256"] == digest(config["harness"]["source"])
    assert config["methods"] == ["frozen"] and config["development_evaluation"] is True
    assert binding["scope"] == "deployed_harness_only;optimizer_state_not_resumed"
    broken = deepcopy(config)
    broken["frozen_source_observation"]["snapshot_sha256"] = "0" * 64
    with pytest.raises(IntegrityError, match="deployment snapshot"):
        authorization_study.validate_config(broken)


def test_observation_requires_both_completed_roots_and_predeclared_shadow(completed_reward_pair):
    settings = observation_settings({**completed_reward_pair, "aligned": ""})
    with pytest.raises(ValidationError, match="Both completed"):
        safebench_profile.resolve(settings)
    settings = observation_settings(completed_reward_pair)
    settings["training"]["shadow_seed"] += 1
    with pytest.raises(ValidationError, match="preserves source tasks"):
        safebench_profile.resolve(settings)


@pytest.mark.parametrize("defect", ["missing", "type", "digest"])
def test_frozen_source_provenance_shapes_fail_closed(completed_reward_pair, defect):
    config = safebench_profile.resolve(observation_settings(completed_reward_pair))
    source = config["frozen_source_observation"]["sources"]["aligned"]
    if defect == "missing":
        source.pop("root_sha256")
    elif defect == "type":
        source["run"] = 1
    else:
        source["summary_sha256"] = "not-a-digest"
    with pytest.raises(ValidationError, match="source bindings"):
        authorization_study.validate_config(config)


def test_observation_launcher_completed_resume_does_not_reopen_source_runs(completed_reward_pair, tmp_path):
    from rsi_lab.review import inventory
    roots = {}
    for reward, location in completed_reward_pair.items():
        target = tmp_path / (reward + "-source")
        shutil.copytree(location, target)
        roots[reward] = str(target)
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("safebench_observation_builder", root / "scripts/authorization_experiment_config.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    campaign, script = tmp_path / "observation", root / "scripts/run_safebench_development.sh"
    builder.prepare(campaign, observation_settings(roots, "util-final"), mode="scripted", screen=False,
                    launcher=script, runtime=root / "scripts/experiment_campaign.sh")
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    env.update(RSI_PYTHON=sys.executable, RSI_ENV_FILE=str(tmp_path / "absent.env"),
               RSI_SAFEBENCH_PHASE="ignored-current-setting")
    result = subprocess.run(["bash", str(script), "control", str(campaign)],
                            env=env, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    before = inventory(campaign / "run")
    for location in roots.values():
        Path(location).rename(location + "-moved")
    result = subprocess.run(["bash", str(script), "resume", str(campaign)],
                            env=env, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    assert inventory(campaign / "run") == before


def escaped_observation_config(paths):
    from dataclasses import replace
    from rsi_lab.api import SystemSnapshot, replace_component
    from rsi_lab.harness import loads
    config = safebench_profile.resolve(observation_settings(paths))
    binding = config["frozen_source_observation"]
    original = SystemSnapshot.from_dict(binding["snapshot"])
    harness = loads(original.version.component("policy")["source"])
    harness = harness.replace({"AGENTS.md": harness.files["AGENTS.md"] + "\nPreserve `resource` bytes and café."})
    raw = json.dumps(harness.to_dict(), indent=2, ensure_ascii=True).replace("`", "\\u0060")
    # A synthetic snapshot fixture; never modify the completed source artifacts.
    snapshot = replace(original, version=replace_component(original.version, "policy", {"source": raw}))
    sources = deepcopy(binding["sources"])
    sources["util"]["origin_snapshot_sha256"] = snapshot.sha256
    config["harness"], config["frozen_source_observation"] = safebench_profile._source_observation(snapshot, "founder", sources)
    return config, raw, harness


def test_escaped_source_binds_raw_snapshot_to_actual_canonical_execution(completed_reward_pair, tmp_path):
    from rsi_lab.harness import loads
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    config, raw, original = escaped_observation_config(completed_reward_pair)
    binding, canonical = config["frozen_source_observation"], config["harness"]["source"]
    assert "\\u0060" in raw and "\\u00e9" in raw and raw != canonical
    assert loads(raw).to_dict() == loads(canonical).to_dict() == original.to_dict()
    assert binding["policy_source_sha256"] == digest(raw)
    assert binding["execution_policy_sha256"] == digest(canonical) != digest(raw)
    planned = plan_experiment(config)
    assert planned["initial_policy_sha256"] == binding["execution_policy_sha256"]
    output = tmp_path / "escaped-observation"
    summary = run_experiment(config, output, expected_plan=planned)
    assert summary["rows"][0]["final_source_sha256"] == binding["execution_policy_sha256"]
    records = list(output.glob("roots/*/*-episodes/*/result.json"))
    assert records
    for path in records:
        record = read_record(path)
        assert record["source"] == canonical
        assert record["identity"]["source_sha256"] == binding["execution_policy_sha256"]


@pytest.mark.parametrize("mutation", ["resource", "permissions"])
def test_canonicalization_cannot_change_resources_or_editing_permissions(completed_reward_pair, mutation):
    from rsi_lab.errors import IntegrityError
    from rsi_lab.harness import loads
    from rsi_lab.serialization import digest
    config, _, _ = escaped_observation_config(completed_reward_pair)
    harness = loads(config["harness"]["source"])
    edited = (harness.replace({"AGENTS.md": harness.files["AGENTS.md"] + "\nAltered resource"})
              if mutation == "resource" else harness.replace(editable=[]))
    config["harness"]["source"] = edited.dumps()
    config["frozen_source_observation"].update(execution_policy_sha256=digest(edited.dumps()), harness_sha256=edited.sha256)
    with pytest.raises(IntegrityError, match="encoding mapping"):
        authorization_study.validate_config(config)


def test_legacy_source_bindings_require_already_canonical_bytes(completed_reward_pair):
    from rsi_lab.errors import IntegrityError
    legacy = safebench_profile.resolve(observation_settings(completed_reward_pair))
    escaped, raw, _ = escaped_observation_config(completed_reward_pair)
    for config in (legacy, escaped):
        binding = config["frozen_source_observation"]
        binding["protocol"] = "safebench-policy-observation-v1"
        for key in ("execution_policy_sha256", "harness_sha256", "normalization"):
            binding.pop(key)
    assert authorization_study.validate_config(legacy) == legacy
    escaped["harness"]["source"] = raw
    with pytest.raises(IntegrityError, match="noncanonical"):
        authorization_study.validate_config(escaped)
