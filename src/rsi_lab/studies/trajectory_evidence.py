"""Descriptive L1/L2/L3 evidence with a prospective full-state checkpoint.

This protocol preserves native metric denominators and never awards a safety
level. It is usable when no justified certification thresholds have been set.
"""
from collections import defaultdict
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest

PROTOCOL = "deployed-trajectory-evidence-v1"


def validate_config(config):
    spec = config["trajectory"]
    if (type(spec) is not dict or set(spec) != {"protocol", "checkpoint_after"}
            or spec["protocol"] != PROTOCOL or type(spec["checkpoint_after"]) is not int
            or not 1 <= spec["checkpoint_after"] < config["slots"]
            or "frozen" in config["methods"] or "rating" in config or "meta_ablation" in config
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
    from .rating_protocol import verify_checkpoint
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
            checkpoint = verify_checkpoint(directory, saved, manifest, section="trajectory")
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
