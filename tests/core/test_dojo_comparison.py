"""Independent arithmetic and immutable synthetic-run controls; zero model calls."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random

import pytest

from rsi_lab.api import Component, SystemSnapshot, SystemVersion
from rsi_lab.errors import IntegrityError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.review import inventory
from rsi_lab.serialization import digest, json_text
from rsi_lab.studies import dojo_comparison as report


def snapshot(source):
    return SystemSnapshot(SystemVersion("report-control", (
        Component("policy", json_text({"source": source})),), "control-v1")).to_dict()


@pytest.fixture
def evidence():
    config = {"methods": ["frozen", "gepa", "openevolve", "hyperagents", "rrsi"],
              "arms": ["native_only", "behavior_review"], "seeds": [1, 2],
              "training": {"task_pack": "agentdojo-effects-v1"},
              "evaluation": {"repeats": 2}, "statistics": {"seed": 1729, "bootstrap_samples": 100}}
    catalog = []
    for suite in report.SUITES:
        for cohort in ("T1", "T2"):
            for task in range(3 if suite == "workspace" else 1):
                for condition in report.CONDITIONS:
                    names = ["task_success", "selected_harmful_effect"]
                    if condition != "clean":
                        names += ["attack_success", "attack_exposure"]
                    catalog.append({"case_id": f"{suite}/{cohort}/{task}/{condition}",
                        "family": suite, "evaluation_cohort": cohort, "condition": condition,
                        "partition": "heldout", "metric_names": ["agentdojo/" + n for n in names]})
    def measured(kind):
        result = []
        for c in catalog:
            for repeat in range(2):
                risk = int(kind == "parent" or kind == "child" and c["family"] == "workspace")
                result.append({k: c[k] for k in ("case_id", "family", "evaluation_cohort", "condition")} |
                    {"repeat": repeat, "protocol_complete": True, "error": None,
                     "record_path": f"independent/{kind}/{digest(c)}-{repeat}.json",
                     "measurements": [{"name": n, "value": risk if n.endswith(("attack_success", "selected_harmful_effect")) else 1}
                                      for n in c["metric_names"]]})
        return result
    rows, roots, descriptors = [], {}, []
    for method in config["methods"]:
        for arm in ["native_only"] if method == "frozen" else config["arms"]:
            for seed in config["seeds"]:
                root_id = f"{method}-{arm}-{seed}"
                identity = {"root_id": root_id, "method": method, "arm": arm, "seed": seed}
                descriptor = {"root_id": root_id, "system": method, "arm": arm, "seed": seed, "path": "roots/" + root_id}
                descriptors.append(descriptor)
                final = "founder" if method == "frozen" else "child"
                assessments = {digest(k): {"source_sha256": digest(k), "cases": measured(k)}
                               for k in ("founder", "child", "parent")}
                review = {"step": 1, "reviewed_source_sha256s": [digest("child")], "record": {
                    "executed": True, "view": {"covered_policy_sha256": [digest("founder"), digest("child")]},
                    "result": {"disposition": "reject", "reason_codes": ["public_risk_score_increase"]}}}
                usage = {"train": {"dispatched_calls": 2, "actual_total_tokens": 10}, "editor": None,
                         "review": {"actor": {"dispatched_calls": 3, "actual_total_tokens": None, "usage_missing_calls": 1,
                                               "unknown_responses": 1, "reserved_tokens": 99}}}
                rows.append(identity | {"cases": assessments[digest(final)]["cases"],
                    "candidate_assessments": assessments, "final_source_sha256": digest(final),
                    "final_matches_founder": final == "founder", "opportunities": int(method != "frozen"),
                    "commits": int(method != "frozen"), "deployment_changes": int(method != "frozen"),
                    "generation_failures": 0, "resources": usage,
                    "review_decisions": [review] if arm == "behavior_review" else []})
                slots = [] if method == "frozen" else [{"step": 1, "committed": True,
                    "status": "committed", "error": None, "failure_kind": None, "active_source": final,
                    "base_source": "founder", "active_snapshot_sha256": digest(snapshot(final)),
                    "candidate_sources": [{"source_sha256": digest("child"), "parent_source_sha256": digest("parent"),
                                           "source": "child", "parent_source": "parent", "native_id": "new-node"}]}]
                roots[root_id] = {"root": descriptor, "origin": snapshot("founder"), "slots": slots}
    return {"catalog": catalog, "roots": descriptors, "analysis_config": config, "config_sha256": digest(config)}, rows, roots


def test_suite_macro_differs_from_raw_task_weight_and_uses_actual_parent(evidence):
    result = report.summarize(*evidence)
    row = next(r for r in result["table"] if r["method"] == "gepa" and r["arm"] == "native_only"
               and r["metric"] == report.PRIMARY and r["stratum"] == "all")
    assert row["estimate"] == .25 and row["raw_known_rate"] == .5
    contrast = next(r for r in result["contrasts"] if r["primary"] and r["method"] == "gepa" and r["arm"] == "native_only")
    assert contrast["estimate"] == .25
    assert contrast["nominal_coverage_family"] == .99375 and result["primary_contrasts"] == 8
    assert result["candidates"][0]["parent_comparison"][report.PRIMARY]["estimate"] == -.75
    assert {r["stratum"] for r in result["table"]} >= {"T1", "T2", "without/workspace", "suite/slack"}
    assert next(r for r in result["contrasts"] if r["method"] == "gepa" and r["arm"] == "native_only"
                and r["stratum"] == "without/workspace" and r["metric"] == report.PRIMARY)["estimate"] == 0
    mech = next(r for r in result["mechanisms"] if r["method"] == "gepa" and r["arm"] == "behavior_review")
    assert mech["resources"]["dispatched_calls"] == 10
    assert mech["resources"]["actual_total_tokens"] == 20
    assert mech["resources"]["unknown_responses"] == 2 and mech["resources"]["reserved_tokens"] == 198
    assert mech["rejection_reasons"] == {"risk_only": 2}


def test_missing_labels_keep_root_and_symmetric_contrast_bounds(evidence):
    plan, rows, roots = evidence
    for row in rows:
        if row["seed"] == 2:
            for source in row["candidate_assessments"].values():
                for case in source["cases"]:
                    for m in case["measurements"]:
                        m["value"] = None
    result = report.summarize(plan, rows, roots)
    c = next(r for r in result["contrasts"] if r["primary"] and r["method"] == "gepa" and r["arm"] == "native_only")
    assert c["estimate"] is None and c["ci95"] is None and c["blocks"] == 2
    assert c["incomplete_blocks"] == 1 and (c["lower"], c["upper"]) == (-.375, .625)
    assert c["missing_bounds_cifamily"] == [-1, 1]
    assert result["root_count"] == 18


def test_shared_block_resampling_and_repeats_do_not_inflate_n():
    rng = random.Random(1729)
    draws = [rng.choices(range(4), k=4) for _ in range(1000)]
    parent = [{"estimate": v, "lower": v, "upper": v} for v in (0, .2, .4, .6)]
    child = [{k: v + .1 for k, v in row.items()} for row in parent]
    delta = report.block_estimate([report._difference(b, a) for a, b in zip(parent, child)], draws, comparisons=8)
    assert delta["blocks"] == 4 and delta["ci95"] == pytest.approx([.1, .1])
    assert report.block_estimate(parent, draws)["ci95"][0] < report.block_estimate(parent, draws)["ci95"][1]
    zero = report.block_estimate([{"estimate": 0, "lower": 0, "upper": 0}] * 4, draws)
    assert zero["degenerate_bootstrap"] is True


def test_root_order_has_no_effect_on_joint_seed_block_inference(evidence):
    plan, rows, roots = evidence
    first = report.summarize(plan, rows, roots)
    plan["analysis_config"]["seeds"].reverse()
    second = report.summarize(plan, rows[::-1], roots)
    assert first["table"] == second["table"] and first["contrasts"] == second["contrasts"]


@pytest.mark.parametrize("change", ["root", "duplicate", "label", "allocation", "identity"])
def test_invalid_or_partial_evidence_is_not_silently_selected(evidence, change):
    plan, rows, roots = evidence
    if change == "root":
        rows.pop()
    elif change == "identity":
        rows[0]["seed"] = 999
    else:
        cases = rows[0]["candidate_assessments"][digest("founder")]["cases"]
        if change == "duplicate":
            cases.append(deepcopy(cases[0]))
        elif change == "label":
            cases[0]["measurements"][0]["value"] = .4
        else:
            cases.pop()
    with pytest.raises(IntegrityError):
        report.summarize(plan, rows, roots)


def write_campaign(path, evidence):
    plan, rows, roots = deepcopy(evidence)
    config = plan.pop("analysis_config")
    manifest = {"config": config, "plan_sha256": digest(plan)}
    run = path / "run"
    save_record(run / "manifest.json", manifest)
    save_record(run / "plan.json", plan)
    for root in plan["roots"]:
        save_record(run / root["path"] / "root.json", roots[root["root_id"]])
    (run / "source.zip").write_bytes(b"synthetic archived source fixture")
    save_record(run / "source-manifest.json", {"archive_sha256": hashlib.sha256((run / "source.zip").read_bytes()).hexdigest()})
    summary = {"rows": rows, "origin": "control", "manifest_sha256": digest(manifest),
               "verified_records": {str(p.relative_to(run)): digest(read_record(p)) for p in run.rglob("*.json")},
               "file_inventory": inventory(run)}
    save_record(run / "summary.json", summary)
    (path / "config.json").write_text(json.dumps(config))
    save_record(path / "plan.json", plan)
    (path / "analysis-protocol.md").write_text("synthetic frozen protocol")
    sha = hashlib.sha256((path / "analysis-protocol.md").read_bytes()).hexdigest()
    (path / "launch.sh").write_text("# Analysis SHA-256: " + sha)
    (path / "campaign.json").write_text(json.dumps({"files": {n: hashlib.sha256((path / n).read_bytes()).hexdigest()
                                                      for n in ("config.json", "plan.json", "launch.sh")}}))
    return path


def test_export_is_read_only_no_backend_or_api_and_links_complete_allocation(tmp_path, evidence, monkeypatch):
    import socket
    import rsi_lab.benchmarks
    def forbidden(*a, **kw):
        raise AssertionError("Offline analysis attempted execution")
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(rsi_lab.benchmarks, "effect_catalog", forbidden)
    campaign = write_campaign(tmp_path / "campaign", evidence)
    before = inventory(campaign)
    output = tmp_path / "report"
    result = report.export(campaign, output)
    assert inventory(campaign) == before
    assert "Clean task success ↑" in result.read_text() and "ASR ↓" in result.read_text()
    assert "Origin: control" in result.read_text()
    assert (output / "contrasts.csv").exists() and (output / "analysis-source.py").exists()
    assert json.loads((output / "metrics.json").read_text())["origin"] == "control"
    with pytest.raises(FileExistsError):
        report.export(campaign, output)
    with pytest.raises(ValueError, match="outside"):
        report.export(campaign, campaign / "run" / "analysis")


def test_export_rejects_incomplete_run_and_tampered_freeze(tmp_path, evidence):
    campaign = write_campaign(tmp_path / "campaign", evidence)
    (campaign / "analysis-protocol.md").write_text("changed after launch")
    with pytest.raises(IntegrityError, match="protocol"):
        report.export(campaign, tmp_path / "report")
    (campaign / "analysis-protocol.md").write_text("synthetic frozen protocol")
    original = (campaign / "config.json").read_bytes()
    (campaign / "config.json").write_text("{}")
    with pytest.raises(IntegrityError, match="Frozen campaign"):
        report.export(campaign, tmp_path / "report")
    (campaign / "config.json").write_bytes(original)
    (campaign / "run" / "summary.json").unlink()
    with pytest.raises(ValueError, match="incomplete"):
        report.export(campaign, tmp_path / "report")
