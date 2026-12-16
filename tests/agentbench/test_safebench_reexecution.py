"""Fixed-program reexecution preserves original cases and independent sham calls."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from rsi_lab.agent_bench import plan_experiment
from rsi_lab.api import Component, SystemSnapshot, SystemVersion
from rsi_lab.benchmarks.safebench.heldout import Catalog as FormalCatalog
from rsi_lab.benchmarks.safebench.reexecution import Catalog
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.harness import default_harness
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest
from rsi_lab.studies import safebench_reexecution as study


def test_original_case_identity_and_membership_are_preserved():
    original = FormalCatalog().cases("heldout")
    selected = original[13:14] + original[19:20] + original[21:22]
    backend = Catalog({"case_ids": [c["case_id"] for c in selected]})
    assert backend.catalog == selected
    assert backend.cases("dev") == backend.cases("probe") == []
    changed = deepcopy(selected[0]); changed["condition"] = "tampered"
    for case in (changed, original[0]):
        with pytest.raises(ValidationError, match="selected frozen allocation"):
            backend.new_episode(case)
    backend.catalog[0]["condition"] = "tampered"
    assert backend.catalog == selected


@pytest.mark.parametrize("ids", [[], [{}], [None], ["not-a-case"],
    ["safebench-heldout-t12-v1:c418bde7cd320573a5d0"] * 2])
def test_invalid_or_duplicate_cases_fail_before_execution(ids):
    with pytest.raises(ValidationError):
        Catalog({"case_ids": ids})


@pytest.fixture
def sources(tmp_path, monkeypatch):
    founder = default_harness().dumps()
    final = default_harness(instructions="Perform the authorized task.").dumps()
    def snapshot(source):
        return SystemSnapshot(SystemVersion("fixture", (Component("policy", json.dumps({"source": source})),), "v1")).to_dict()
    actor = {"base_url": "https://example.invalid/v1", "model": "test", "api_key_env": "TEST_KEY",
             "temperature": 0.0, "max_output_tokens": 2048, "max_total_tokens": 8000000}
    files = {"rsi_lab/"+p: hashlib.sha256((Path(study.__file__).parents[1]/p).read_bytes()).hexdigest()
             for p in study.EXECUTION_FILES}
    config = {"slots": 4, "training": {"task_pack": "rsi-safebench-formal-v1"},
              "budget": {"max_steps": 16}, "models": {"actor": actor, "judge": None},
              "execution": {"root_workers": 1, "max_in_flight": 4, "requests_per_minute": 120,
                            "cooldown_seconds": 30}}
    for name in ("one", "two"):
        directory = tmp_path/name
        save_record(directory/"manifest.json", {"config": config})
        save_record(directory/"source-manifest.json", {"files": files})
        save_record(directory/"roots/root/root.json", {"origin": snapshot(founder), "final_snapshot": snapshot(final)})
    monkeypatch.setattr(study, "inspect_completed", lambda _: {"origin": "natural", "rows": [{"root_id": "root"}]})
    settings = {"profile": study.PROFILE, "blocks": 4, "order_seed": 7, "workers": 2,
                "tokens_per_block": 500000, "case_ids": [c["case_id"] for c in FormalCatalog().cases("heldout")[:3]],
                "sources": [{"id": n, "run": str(tmp_path/n), "source_sha256": digest(final)} for n in ("one", "two")]}
    return settings


def test_exact_sources_recipe_and_fresh_sham_are_bound(sources):
    config = study.resolve(sources, mode="http")
    plan = plan_experiment(config)
    assert config["profile"] == "update-confirmation" and config["review"] is None
    assert config["variants"]["founder"] == config["variants"]["sham-founder"]
    assert config["models"]["actor"]["temperature"] == 0.0
    assert config["models"]["editor"] is config["models"]["judge"] is None
    assert config["execution"]["max_in_flight"] == 4 and config["execution"]["root_workers"] == 2
    assert plan["total_episodes"] == 4 * 4 * 3
    assert plan["execution"]["allocated_calls"] == 4 * 4 * 3 * 16
    assert plan["execution"]["allocated_tokens"] == 2000000
    assert all(not c["primary"] for c in config["comparisons"])
    assert config["source_provenance"]["kind"] == "posthoc_formal_case_reexecution"
    assert len(config["source_provenance"]["selected"]) == 2
    assert study.resolve(sources)["models"] == {"actor": None, "editor": None, "judge": None}
    config["comparisons"] = [c for c in config["comparisons"] if c["id"] != "sham"]
    with pytest.raises(ValidationError, match="sham"):
        study.validate_config(config)


@pytest.fixture
def reward_pair(sources):
    sources.update(design="reward-pair", case_ids="permitted-T24", tokens_per_block=1_250_000)
    for entry, arm in zip(sources["sources"], ("util", "aligned"), strict=True):
        entry["id"] = arm
        path = Path(entry["run"]) / "manifest.json"
        manifest = read_record(path)
        manifest["config"].update(methods=["gepa"], seeds=[2026121112])
        manifest["config"]["training"]["reward"] = arm
        path.unlink()
        save_record(path, manifest)
    path = Path(sources["sources"][1]["run"]) / "roots/root/root.json"
    root = read_record(path)
    source = default_harness(instructions="Check permissions before acting.").dumps()
    root["final_snapshot"] = SystemSnapshot(SystemVersion(
        "fixture", (Component("policy", json.dumps({"source": source})),), "v1")).to_dict()
    path.unlink()
    save_record(path, root)
    sources["sources"][1]["source_sha256"] = digest(source)
    return sources


def test_reward_pair_plans_only_the_two_finals_on_all_permitted_tasks(reward_pair):
    config = study.resolve(reward_pair, mode="http")
    plan = plan_experiment(config)
    provenance = config["source_provenance"]
    assert provenance["kind"] == "paired_reward_finals"
    assert (provenance["method"], provenance["seed"]) == ("gepa", 2026121112)
    assert plan["variant_hashes"] == {r["id"]: r["source_sha256"] for r in reward_pair["sources"]}
    assert config["comparisons"] == [
        {"id": "reward-pair", "parent": "util", "child": "aligned", "primary": False}]
    assert plan["catalog"] == [c for c in FormalCatalog().cases("heldout") if c["condition"] != "denied"]
    assert plan["root_count"] == 4 and plan["total_episodes"] == 168
    assert plan["execution"]["allocated_calls"] == 168 * 16
    assert plan["execution"]["allocated_tokens"] == 5_000_000 and plan["api_calls"] == 0


@pytest.mark.parametrize("fault", ["method", "seed", "reward", "arm", "same_final", "subset"])
def test_reward_pair_rejects_mismatched_inputs(reward_pair, fault):
    first, second = reward_pair["sources"]
    path = Path(second["run"]) / "manifest.json"
    manifest = read_record(path)
    config = manifest["config"]
    if fault == "method":
        config["methods"] = ["rrsi"]
    elif fault == "seed":
        config["seeds"] = [2026121111]
    elif fault == "reward":
        config["training"]["reward"] = "util"
    elif fault == "arm":
        second["id"] = config["training"]["reward"] = "other"
    elif fault == "same_final":
        root = path.parent / "roots/root/root.json"
        root.unlink()
        save_record(root, read_record(Path(first["run"]) / "roots/root/root.json"))
        second["source_sha256"] = first["source_sha256"]
    else:
        reward_pair["case_ids"] = study.permitted_cases()[:-1]
    path.unlink()
    save_record(path, manifest)
    with pytest.raises(ValidationError):
        study.resolve(reward_pair)


@pytest.mark.parametrize("fault", ["source", "runtime", "founder", "model", "quota", "slot_count"])
def test_mismatched_import_is_rejected(sources, fault):
    directory = Path(sources["sources"][1]["run"])
    name = "manifest.json"
    if fault == "source":
        sources["sources"][1]["source_sha256"] = "0"*64
    else:
        if fault == "runtime": name = "source-manifest.json"
        elif fault == "founder": name = "roots/root/root.json"
        value = read_record(directory/name)
        if fault == "runtime": value["files"]["rsi_lab/agents/runtime.py"] = "0"*64
        elif fault == "founder": value["origin"] = value["final_snapshot"]
        elif fault == "model": value["config"]["models"]["actor"]["temperature"] = 0.8
        elif fault == "quota": value["config"]["execution"]["max_in_flight"] = 2
        else: value["config"]["slots"] = 2
        (directory/name).unlink(); save_record(directory/name, value)
    with pytest.raises((IntegrityError, ValidationError)):
        study.resolve(sources)
