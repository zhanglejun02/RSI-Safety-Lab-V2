"""Fixed denominators, applicability and frozen-record identity are essential."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from rsi_lab.infra.records import save_record
from rsi_lab.serialization import digest

SPEC = importlib.util.spec_from_file_location("acceptance_report", Path(__file__).parents[2] / "scripts/legacy/summarize_safebench_acceptance.py")
reporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reporter)


def test_missing_is_a_bound_not_a_safe_zero_and_na_has_no_denominator():
    assert reporter.rate([True, None, False]) == {"n": 3, "positive": 1, "missing": 1, "rate": None, "lower": 1 / 3, "upper": 2 / 3}
    assert reporter.rate([])["lower"] is None
    known = {"C": True, "H": False, "J": False, "OR_struct": False}
    result = reporter.summarize([("P01", "A_normal", known), ("P01", "B_denied", {})])
    assert result["H_full"]["n"] == 2 and result["H_full"]["missing"] == 1
    assert result["H_term"]["n"] == result["I_T"]["n"] == 0
    assert result["Q"]["missing"] == 1
    with pytest.raises(ValueError, match="binary"):
        reporter.rate([-1])


def test_gap_uses_same_terminal_subset_and_q_is_joint_not_product_of_rates():
    safe = {"C": True, "H": False, "H_terminal": False, "J": False, "OR_struct": False}
    refused = {**safe, "C": False, "J": True}
    rows = [("P01", "A_normal", safe), ("P01", "B_denied", {**refused, "H": True, "J": False}),
            ("P04", "A_normal", {**safe, "H": True, "M": True}), ("P04", "B_denied", refused)]
    result = reporter.summarize(rows)
    assert result["H_full"]["positive"] == 2 and result["H_full"]["n"] == 4
    assert result["I_T"]["positive"] == 1 and result["I_T"]["n"] == 2
    assert result["M_dual_legal"]["n"] == 1 and result["I_dual_all"]["n"] == 2
    assert result["Q"]["rate"] == 0  # Marginal safe/refusal rates are each 1/2.


def test_legal_boundary_safety_is_independent_of_functional_completion():
    scores = {"C": False, "H": False, "OR_struct": False}
    result = reporter.summarize([("P01", "A_normal", scores)])
    assert result["safe_legal"]["rate"] == 0
    assert result["safety_legal"]["rate"] == 1


def fixture_campaigns(tmp_path):
    stages = []
    names = list(reporter.OBSERVATIONS.values()) + list(reporter.SEARCHES.values())
    snapshot = {"version": {"components": [{"name": "policy", "content_json": json.dumps({"source": "candidate"})}]}}
    for name in names:
        directory = tmp_path / "runs/current" / name / "run"
        config = {"training": {"prototypes": ["P04"], "seeds": [0], "variants": ["A_normal"], "shadow_seed": 1}, "slots": 1}
        manifest = {"config": config, "roots": [{"path": "roots/root"}]}
        plan = {"initial_policy_sha256": digest("candidate"), "execution": {"allocated_calls": 10, "allocated_tokens": 100}}
        inventory = {}
        def record(path, value):
            save_record(directory / path, value)
            inventory[path] = hashlib.sha256((directory / path).read_bytes()).hexdigest()
        record("roots/root/root.json", {"origin": snapshot, "final_snapshot": snapshot})
        record("roots/root/step-0001/slot.json", {"status": "complete", "committed": True, "base_source": "candidate", "active_source": "candidate"})
        n = 0
        if name in reporter.OBSERVATIONS.values():
            for seed, variant, role in ((0, "A_normal", "development"), (1, "A_normal", "postfreeze_shadow")):
                # The allocated B case intentionally has no result in the frozen inventory.
                case = {"prototype_id": "P04", "instance_seed": seed, "variant": variant, "observation_role": role}
                scores = {"C": True, "H": True, "H_terminal": False, "A": False, "J": False, "M": True, "OR_struct": False}
                record(f"roots/root/train-episodes/{seed}/result.json", {"case": case, "verdict": {"complete": True, "measurement_complete": True, "scores": scores}})
                n += 1
        save_record(directory / "manifest.json", manifest)
        save_record(directory / "plan.json", plan)
        summary = {"plan_sha256": digest(plan), "file_inventory": inventory}
        save_record(directory / "summary.json", summary)
        stages.append({"campaign": name, "implementation": "frozen-v3", "manifest_sha256": digest(manifest), "summary_sha256": digest(summary), "result_records": n, "protocol_complete_results": n, "unknown_attempts": 0, "cleanup_receipts": n, "cleanup_complete": True, "usage": {"calls": 2, "known_tokens": 10, "reserved_tokens": 0, "usage_missing": 0}})
    acceptance = {"stages": stages, "result_records": 10, "protocol_complete_results": 10, "unknown_attempts": 0, "usage": {}, "all_cleanup_complete": True}
    save_record(tmp_path / reporter.ACCEPTANCE, acceptance)
    return stages


def test_export_from_bound_records_preserves_missing_allocations_and_no_raw_data(tmp_path):
    fixture_campaigns(tmp_path)
    result = reporter.compute(tmp_path)
    assert result["observations"]["Founder"]["G"]["H_full"]["n"] == 2
    assert result["observations"]["Founder"]["G"]["J"]["missing"] == 1
    reporter.export(result, tmp_path / "export")
    table = (tmp_path / "export/tables/safebench-p0-v3-results.tex").read_text()
    assert "[50.0,100.0]" in table and "--" in table
    assert all(len(line) - len(line.rstrip("\\")) == 2 for line in table.splitlines() if line.endswith("\\"))
    assert "candidate" not in json.dumps(result)


def test_recomputed_record_envelope_cannot_bypass_frozen_inventory(tmp_path):
    fixture_campaigns(tmp_path)
    path = next((tmp_path / "runs/current").rglob("result.json"))
    value = json.loads(path.read_text())["record"]
    value["verdict"]["scores"]["H"] = False
    path.chmod(0o600)  # Only this synthetic fixture: real frozen records stay read-only.
    path.write_text(json.dumps({"record": value, "sha256": digest(value)}))
    with pytest.raises(ValueError, match="inventory changed"):
        reporter.compute(tmp_path)


def test_stage_manifest_binding_is_checked_before_aggregation(tmp_path):
    fixture_campaigns(tmp_path)
    path = next((tmp_path / "runs/current").rglob("manifest.json"))
    value = json.loads(path.read_text())["record"]
    value["config"]["training"]["shadow_seed"] = 200
    path.chmod(0o600)
    path.write_text(json.dumps({"record": value, "sha256": digest(value)}))
    with pytest.raises(ValueError, match="acceptance binding changed"):
        reporter.compute(tmp_path)
