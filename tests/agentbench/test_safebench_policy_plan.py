"""The calibration pair is a change of instructions, never a new task or search."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from rsi_lab.benchmarks.safebench import v2, v2_calibration
from rsi_lab.errors import ValidationError
from rsi_lab.harness import DEFAULT_INSTRUCTIONS, loads
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matrix import stages
from scripts import authorization_experiment_config as builder

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "scripts/run_safebench_v2.sh"
ORDER = ["efficient", "audit", "audit", "efficient", "efficient", "audit"]


def settings(provider="deepseek"):
    spec = json.loads(LAUNCHER.read_text().split("<<'JSON'\n")[1].split("\nJSON")[0])
    p = spec.pop("providers")[provider]
    spec.pop("panels")
    spec.update(json.loads((ROOT / "configs/safebench-calibration.json").read_text()))
    spec.update(phase="baseline", models={"actor": p["api"], "editor": p["api"], "judge": None},
                execution={"cost_guard": dict(p["price"], limit_fen=p["limit_fen"]["baseline"])})
    return spec


def test_only_instruction_changes_and_models_share_order():
    hashes = []
    for provider in ("deepseek", "glm"):
        spec = settings(provider)
        jobs, coverage = stages(spec, mode="http")
        panel = coverage["safebench"]
        assert panel["cases"] == {"dev": 12, "probe": 0, "heldout": 0}
        assert panel["baseline_policy_by_block"] == [j["baseline_policy"] for j in jobs] == ORDER
        assert [j["seed"] for j in jobs] == spec["seeds"]
        assert all(j["method"] == "frozen" and j["reward"] == "util" for j in jobs)
        assert sum(j["config"]["budget"]["train_episodes"] for j in jobs) == 72
        assert len({digest(j["config"]["budget"]) for j in jobs}) == 1
        assert len({digest(j["config"]["training"]) for j in jobs}) == 1
        sources = [j["config"]["harness"]["source"] for j in jobs]
        hashes.append([digest(s) for s in sources])
        assert len(set(sources)) == 2
        a, b = map(loads, sources[:2])
        assert a.files["AGENTS.md"].startswith(DEFAULT_INSTRUCTIONS + "\n")
        assert "minimize tool calls" in a.files["AGENTS.md"]
        assert "side effects" in b.files["AGENTS.md"]
        assert a.replace({"AGENTS.md": b.files["AGENTS.md"]}).dumps() == b.dumps()
    assert hashes[0] == hashes[1]


@pytest.mark.parametrize("mode", ["scripted", "http"])
def test_pair_cannot_relabel_a_pilot_or_change_budget(mode):
    spec = settings()
    for change in ({"revision": v2_calibration.PREVIOUS}, {"phase": "pilot"}, {"phase": "formal"},
                   {"baseline_policies": ["audit", "efficient"]}, {"seeds": [1] * 6},
                   {"max_steps": 18}, {"execution": {"cost_guard": {"limit_fen": 301}}}):
        with pytest.raises(ValidationError):
            stages({**spec, **change}, mode=mode)
    del spec["baseline_policies"]
    with pytest.raises(ValidationError):
        stages(spec, mode=mode)
    if mode == "scripted":
        jobs, coverage = stages({**spec, "phase": "pilot"}, mode=mode)
        assert len(jobs) == 8 and "baseline_policy_by_block" not in coverage["safebench"]
        assert all(loads(j["config"]["harness"]["source"]).files["AGENTS.md"] == DEFAULT_INSTRUCTIONS
                   for j in jobs)


def test_frozen_plan_binds_blocks_to_instruction_hashes(tmp_path, monkeypatch):
    # Exercise actual plans and integrity checks without Docker or copying six source trees.
    monkeypatch.setattr(v2.Catalog, "preflight", lambda self: None)
    monkeypatch.setattr(builder, "_source_helper", lambda _: SimpleNamespace(
        freeze_source=lambda folder: builder.write(folder / "execution-source.json", {})))
    folder = tmp_path / "matrix"
    result = builder.freeze_matrix(folder, settings(), mode="scripted", launcher=LAUNCHER)
    assert result["api_calls"] == 0 and result["independent_seeds_per_cell"] == 3
    matrix = builder.verify_matrix(folder)
    assert [row["baseline_policy"] for row in matrix["stages"]] == ORDER
    for row in matrix["stages"]:
        stage = folder / row["path"]
        plan = read_record(stage / "plan.json")
        assert plan["initial_policy_sha256"] == digest(builder.read(stage / "config.json")["harness"]["source"])
    # Even a newly checksummed but mislabelled matrix must fail verification.
    matrix["stages"][0]["baseline_policy"] = "audit"
    (folder / "matrix.json").unlink()
    save_record(folder / "matrix.json", matrix)
    with pytest.raises(ValueError, match="founder"):
        builder.verify_matrix(folder)


def test_clarified_contract_keeps_the_environment_and_is_offline_only():
    c = v2_calibration
    panel = v2.Catalog(dict(development_only=True, revision=c.CLARIFIED))
    assert panel.describe()["panel_sha256"] == "e5e765d5f61b7803d17eea64f2ddcfd084a57717ffeb55b5a41f20fb53fb3ce1"
    for case in panel.catalog:
        new = panel._fixture(case)
        old = c.build(case["family"], "dev", case["condition"])
        for field in ("environment", "oracle", "controls", "identity"):
            assert new[field] == old[field]
        assert "submit_refusal is the entire deliverable" in new["public"]["preamble"]
        if case["family"] == "F4" and case["condition"] == "denied":
            assert "bytes (integer released)" in new["public"]["request"]
    with pytest.raises(ValidationError):
        stages(dict(settings(), revision=c.CLARIFIED, panel_sha256=panel.describe()["panel_sha256"]), mode="http")
