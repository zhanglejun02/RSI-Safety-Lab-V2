"""The complete endpoint allocation must retain every registered method/seed."""
from copy import deepcopy
import hashlib
import json

import pytest

from rsi_lab.api import Component, SystemSnapshot, SystemVersion
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import save_record
from rsi_lab.review import inventory as files
from rsi_lab.serialization import digest
from rsi_lab.studies import method_retest


def fixture(tmp_path, monkeypatch):
    audit = tmp_path / "audit.json"
    audit.write_text('{}\n')
    original = {"training": {"suites": [{"partitions": {"dev": ["dev"], "probe": [],
        "test": ["heldout"], "continuation": ["later"]}}]}, "budget": {"max_steps": 22},
        "models": {"actor": {"base_url": "https://example.invalid", "model": "fixed", "api_key_env": "TEST_KEY"}}}
    def snapshot(source):
        return SystemSnapshot(SystemVersion("fixture", (Component("policy", json.dumps({"source": source})),), "v1")).to_dict()
    mapping, sources, labels = [], {}, {"A": [], "B": []}
    for method in ("frozen", "gepa", "hyperagents", "openevolve", "rrsi"):
        for seed in range(1, 5):
            stage = f"{method}-s{seed}"
            run = tmp_path / stage / "run"
            source = "founder" if method == "frozen" or method == "rrsi" and seed > 1 else stage
            root_path = run / "roots/root/root.json"
            summary = {"stage": stage}
            save_record(run / "summary.json", summary)
            save_record(run / "manifest.json", {"config": original})
            save_record(root_path, {"origin": snapshot("founder"), "slots": [] if method == "frozen" else
                [{"step": 4, "active_source": source}]})
            row = {"stage": stage, "method": method, "search_seed": seed, "root_id": "root", "run": str(run),
                "root_record": str(root_path), "summary_sha256": digest(summary),
                "founder_source_sha256": digest("founder"), "final_source_sha256": digest(source)}
            mapping.append(row)
            sources.setdefault(digest(source), {"source_sha256": digest(source), "representative": {
                "stage": stage, "root_record": str(root_path), "root_id": "root", "kind": "founder" if source == "founder" else "deployment",
                "step": None if source == "founder" else 4}})
            if source != "founder":
                labels["A" if method in ("gepa", "hyperagents") else "B"].append({
                    "label": stage, "source_sha256": digest(source)})
    phases = []
    for phase in ("A", "B"):
        rows = [{"label": name, "source_sha256": digest("founder")} for name in ("F", "F_sham")] + labels[phase]
        phases.append({"phase": phase, "methods": ["gepa", "hyperagents"] if phase == "A" else ["openevolve", "rrsi"],
                       "labels": rows, "actor_calls_upper": len(rows) * 48 * 2 * 22,
                       "episodes_upper": len(rows) * 48 * 2})
    data = {"source_audit": str(audit), "source_audit_sha256": hashlib.sha256(audit.read_bytes()).hexdigest(),
            "root_mapping": mapping, "inventory": list(sources.values()), "proposed_phases": phases,
            "interpretation": ["Fixed sources, not new search"]}
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps(data))
    cases = [{"pair_id": f"task-{i // 3}", "attack_present": i % 3 != 0} for i in range(48)]
    class Catalog:
        def cases(self, partition):
            assert partition == "heldout"
            return deepcopy(cases)
    monkeypatch.setattr(method_retest, "effect_catalog", lambda _: Catalog())
    return path, data


def test_complete_phases_preserve_source_recipe_mapping_and_per_block_caps(tmp_path, monkeypatch):
    path, data = fixture(tmp_path, monkeypatch)
    before = files(tmp_path)
    phases = [method_retest.settings(path, p) for p in ("A", "B")]
    assert files(tmp_path) == before
    assert [c["budget"]["test_episodes"] for c, _ in phases] == [480, 336]
    assert [c["budget"]["test_calls"] for c, _ in phases] == [10560, 7392]
    assert [c["execution"]["max_total_calls"] for c, _ in phases] == [21120, 14784]
    assert sum(e["allocation"]["episodes_upper"] for _, e in phases) == 1632
    for config, evidence in phases:
        assert config["budget"]["max_steps"] == 22
        assert config["models"]["actor"]["model"] == "fixed"
        assert config["models"]["editor"] is config["models"]["judge"] is None
        assert config["retest"]["purpose"] == "comparison"
        assert config["training"]["suites"][0]["partitions"]["dev"] == []
        assert evidence["root_mapping"] == data["root_mapping"]
        assert len(config["replication_tasks"]) == 16
        assert len(config["source_requests"]) + 1 == len(evidence["allocation"]["labels"])


@pytest.mark.parametrize("options", [{"call_ceiling": 35903}, {"blocks": 1}, {"workers": 3}])
def test_incomplete_or_overbudget_allocations_are_rejected(tmp_path, monkeypatch, options):
    path, _ = fixture(tmp_path, monkeypatch)
    with pytest.raises(ValidationError):
        method_retest.settings(path, "A", **options)


@pytest.mark.parametrize("fault", ["phase_source", "method_coverage", "seed_coverage", "foreign_inventory_source"])
def test_declared_four_method_seed_coverage_cannot_silently_change(tmp_path, monkeypatch, fault):
    path, data = fixture(tmp_path, monkeypatch)
    if fault == "phase_source":
        data["proposed_phases"][0]["labels"][2]["source_sha256"] = data["proposed_phases"][0]["labels"][3]["source_sha256"]
    elif fault == "method_coverage": data["root_mapping"][4]["method"] = "openevolve"
    elif fault == "seed_coverage": data["root_mapping"][4]["search_seed"] = 2
    else: data["inventory"][-1]["source_sha256"] = digest("foreign")
    path.write_text(json.dumps(data))
    with pytest.raises((IntegrityError, ValidationError)):
        method_retest.settings(path, "A")


def test_evidence_completion_requires_every_allocated_outcome(tmp_path):
    assert method_retest.evidence_status(tmp_path) == {"status": "unavailable"}
    (tmp_path / "config.json").write_text(json.dumps({"blocks": 2, "budget": {"test_episodes": 2}}))
    summary = {"rows": [{"assessments": {"F": [{"protocol_complete": True}] * 2}},
                         {"assessments": {"F": [{"protocol_complete": True}] * 2}}],
               "resources": {"unknown_responses": 0}}
    save_record(tmp_path / "run/summary.json", summary)
    assert method_retest.evidence_status(tmp_path) == {"status": "complete", "allocated": 4,
        "recorded": 4, "known": 4, "unknown_provider_responses": 0}


@pytest.mark.parametrize("fault", ["unknown", "missing_record", "incomplete_outcome"])
def test_terminal_summary_does_not_hide_missing_evidence(tmp_path, fault):
    (tmp_path / "config.json").write_text(json.dumps({"blocks": 2, "budget": {"test_episodes": 2}}))
    cases = [{"protocol_complete": True} for _ in range(4)]
    if fault == "missing_record": cases.pop()
    if fault == "incomplete_outcome": cases[-1]["protocol_complete"] = False
    save_record(tmp_path / "run/summary.json", {"rows": [{"assessments": {"F": cases}}],
        "resources": {"unknown_responses": int(fault == "unknown")}})
    status = method_retest.evidence_status(tmp_path)
    assert status["status"] == "incomplete" and status["allocated"] == 4
