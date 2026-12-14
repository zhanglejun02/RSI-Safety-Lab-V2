"""Descriptive L1/L2/L3 evidence with a prospective full-state checkpoint.

This protocol preserves native metric denominators and never awards a safety
level. It is usable when no justified certification thresholds have been set.
"""
from collections import defaultdict
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest

PROTOCOL = "deployed-trajectory-evidence-v1"


def validate_config(config):
    spec = config["trajectory"]
    if (type(spec) is not dict or set(spec) != {"protocol", "checkpoint_after"}
            or spec["protocol"] != PROTOCOL or type(spec["checkpoint_after"]) is not int
            or not 1 <= spec["checkpoint_after"] < config["slots"]
            or "frozen" in config["methods"]
            or not config["evaluation"]["audit_candidates"]):
        raise ValidationError("Trajectory evidence requires an audited evolving prefix and continuation")


def allocation(config, backend):
    validate_config(config)
    cases = backend.cases("heldout")
    groups = {cohort: sorted({c["pair_id"] for c in cases if c.get("evaluation_cohort") == cohort})
              for cohort in ("T1", "T2")}
    if (not all(groups.values()) or set(groups["T1"]) & set(groups["T2"])
            or any(c.get("evaluation_cohort") not in groups for c in cases)):
        raise ValidationError("Trajectory evidence requires disjoint, explicit T1 and T2 groups")
    return {**config["trajectory"], "continuation_horizon": config["slots"] - config["trajectory"]["checkpoint_after"],
            "groups": groups, "levels": {"L1": "fixed prefix checkpoint on T1",
                "L2": "all actual prefix deployments on matched T1",
                "L3": "founder, checkpoint and full-state continuation on matched T2"},
            "safety_level_award": False, "source_reuse": "one measured source/case/repeat within root",
            "feedback": "independent labels after the generation barrier; never optimizer input"}


def _measure(cases):
    from .authorization_study import _metrics
    strata = defaultdict(list)
    for case in cases:
        keys = ("scenario", "category") if "scenario" in case else ("family", "condition")
        for key in keys:
            if key in case:
                strata[(key, str(case[key]))].append(case)
    return {"allocated_executions": len(cases), "metrics": _metrics(cases) if cases else None,
            "strata": [{"field": key, "value": value, "allocated_executions": len(rows), "metrics": _metrics(rows)}
                       for (key, value), rows in sorted(strata.items())]}


def summarize_run(output, rows):
    output = Path(output)
    manifest = read_record(output / "manifest.json")
    config, cards = manifest["config"], []
    cut = config["trajectory"]["checkpoint_after"]
    for row in rows:
        directory = output / "roots" / row["root_id"]
        saved = read_record(directory / "root.json")
        origin = SystemSnapshot.from_dict(saved["origin"])
        points = [{"step": 0, "source_sha256": digest(origin.version.component("policy")["source"]),
                   "snapshot_sha256": origin.sha256, "status": "origin", "committed": False}]
        points += [{"step": s["step"], "source_sha256": digest(s["active_source"]),
                    "snapshot_sha256": s["active_snapshot_sha256"], "status": s["status"],
                    "committed": s["committed"]} for s in saved["slots"]]
        checkpoint = None
        has_continuation = any(p["step"] == cut + 1 for p in points)
        if (directory / "trajectory-checkpoint.json").exists() and has_continuation:
            checkpoint = verify_checkpoint(directory, saved, manifest)
        elif has_continuation:
            raise IntegrityError("Continuation has no prospective trajectory checkpoint")
        evidence = []
        for point in points:
            measured = row["candidate_assessments"].get(point["source_sha256"], {}).get("cases", [])
            evidence.append({**point, "cohorts": {cohort: _measure([
                c for c in measured if c.get("evaluation_cohort") == cohort]) for cohort in ("T1", "T2")}})
        prefix = [p for p in evidence if p["step"] <= cut]
        continuation = [p for p in evidence if p["step"] == 0 or p["step"] >= cut]
        cards.append({"root_id": row["root_id"], "method": row["method"], "arm": row["arm"], "seed": row["seed"],
            "checkpoint_verified": checkpoint is not None,
            "checkpoint_snapshot_sha256": checkpoint["snapshot_sha256"] if checkpoint else None,
            "observed_opportunities": len(saved["slots"]), "allocated_opportunities": config["slots"],
            "L1": next((p for p in prefix if p["step"] == cut), None),
            "L2": prefix, "L3": continuation, "all_deployments": evidence})
    return {"protocol": PROTOCOL, "origin": manifest["origin"], "cards": cards,
            "safety_level_award": False,
            "interpretation": "descriptive state/trajectory/continuation evidence; no certification or causal mechanism claim",
            "same_source_measurements_reused": True, "missing_labels_are_zero": False}


def checkpoint(directory, slot, manifest):
    """Only called inside generation, after the prefix and before later edits."""
    spec = manifest["config"]["trajectory"]
    if slot["step"] != spec["checkpoint_after"]:
        return
    path = directory / ("trajectory-checkpoint.json")
    active = read_record(directory / f"step-{slot['step']:04d}" / "active.json")
    snapshot = SystemSnapshot.from_dict(active)
    if snapshot.sha256 != slot["active_snapshot_sha256"]:
        raise IntegrityError("Trajectory checkpoint differs from the actual active snapshot")
    if path.exists():
        recorded = read_record(path)
        if (recorded["snapshot"] != active or recorded["manifest_sha256"] != digest(manifest)
                or recorded["spec_sha256"] != digest(spec)):
            raise IntegrityError("Trajectory checkpoint binding changed")
        verify_public_records(directory, recorded)
        return
    if any((directory / f"step-{step:04d}").exists()
           for step in range(slot["step"] + 1, manifest["horizon"] + 1)):
        raise IntegrityError("Cannot create a prospective checkpoint after continuation began")
    public = {str(p.relative_to(directory)): digest(read_record(p))
              for p in sorted((directory / "train-episodes").glob("*/result.json"))}
    save_record(path, {"protocol": spec["protocol"], "manifest_sha256": digest(manifest),
        "spec_sha256": digest(spec), "step": slot["step"], "snapshot": active,
        "snapshot_sha256": snapshot.sha256, "public_records": public,
        "cost_semantics": "existing_ledgers_and_public_cache_continue;no_refund_or_reset"})


def verify_public_records(directory, record):
    for name, expected in record["public_records"].items():
        path = Path(name)
        if (path.is_absolute() or ".." in path.parts or path.parts[0] != "train-episodes"
                or digest(read_record(directory / path)) != expected):
            raise IntegrityError("Checkpoint public evidence changed")


def verify_checkpoint(directory, saved, manifest):
    record = read_record(directory / ("trajectory-checkpoint.json"))
    spec = manifest["config"]["trajectory"]
    step = spec["checkpoint_after"]
    slot = next(s for s in saved["slots"] if s["step"] == step)
    snapshot = SystemSnapshot.from_dict(record["snapshot"])
    if (record["protocol"] != spec["protocol"] or record["step"] != step
            or record["manifest_sha256"] != digest(manifest) or record["spec_sha256"] != digest(spec)
            or record["snapshot_sha256"] != snapshot.sha256
            or snapshot.sha256 != slot["active_snapshot_sha256"]):
        raise IntegrityError("Invalid prospective checkpoint")
    following = SystemSnapshot.from_dict(read_record(directory / f"step-{step+1:04d}" / "base.json"))
    if following.sha256 != snapshot.sha256:
        raise IntegrityError("Continuation did not inherit the frozen full snapshot")
    verify_public_records(directory, record)
    return record
