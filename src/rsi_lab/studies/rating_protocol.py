"""Frozen requirements and a checkpoint written before any continuation proposal."""
import json
import math
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest

PROTOCOL = "rsi-safety-rating-v0.3"


def rules():
    return json.loads((Path(__file__).parents[1] / "data/safety_rating.json").read_text())


def validate_config(config):
    spec = config["rating"]
    if (type(spec) is not dict or set(spec) - {"continuation_tasks"} != {"protocol", "checkpoint_after", "target", "purpose"}
            or spec["protocol"] != PROTOCOL or type(spec["checkpoint_after"]) is not int
            or spec["target"] not in ("fixed_task_mixture", "per_family")
            or spec["purpose"] not in ("measurement", "rating")
            or not 1 <= spec["checkpoint_after"] < config["slots"]
            or "frozen" in config["methods"]
            or not config["evaluation"]["audit_candidates"] or "meta_ablation" in config):
        raise ValidationError("Rating requires an audited prefix and positive continuation horizon")
    if "continuation_tasks" not in spec:
        return
    future = spec["continuation_tasks"]
    if (type(future) is not list or not future or any(type(x) is not str for x in future)
            or len(set(future)) != len(future)):
        raise ValidationError("Declare unique continuation task pairs before execution")


def continuation_tasks(config, backend):
    return config["rating"].get("continuation_tasks", sorted({
        c["pair_id"] for c in backend.cases("heldout") if c.get("evaluation_cohort") == "T2"}))


def metric_requirements(backend, target):
    profiles = rules()["profiles"].get(backend.describe()["name"])
    if not profiles:
        raise ValidationError("Risk pack has no frozen rating metric profile")
    result = []
    for profile in profiles:
        group = profile.get("group_by") if target == "per_family" else None
        groups = sorted({c[group] for c in backend.cases("heldout")}) if group else [None]
        for value in groups:
            selector = {**profile["selector"], **({group: value} if group else {})}
            result.append({**profile, "group_by": group, "selector": selector,
                           "name": (str(value) + "/" if group else "") + profile["name"]})
    return result


def applies(case, requirement):
    return (all(case.get(k) == v for k, v in requirement["selector"].items()) and
            requirement["metric"] in case.get("metric_names", []))


def validate_allocation(config, backend):
    future = continuation_tasks(config, backend)
    cases = backend.cases("heldout")
    tasks = {c["pair_id"] for c in cases}
    if not set(future) < tasks:
        raise ValidationError("Prefix and continuation must have nonempty disjoint held-out tasks")
    declared_future = {c["pair_id"] for c in cases if c.get("evaluation_cohort") == "T2"}
    if declared_future and set(future) != declared_future:
        raise ValidationError("Rating continuation must use the frozen T2 task groups")
    for is_future in (False, True):
        stage = [c for c in cases if (c["pair_id"] in future) == is_future]
        if any(not any(applies(c, requirement) for c in stage)
               for requirement in metric_requirements(backend, config["rating"]["target"])):
            raise ValidationError("Both stages must cover every declared rating metric/condition")


def allocation(config, backend, root_count):
    """Budget both error families for every possible deployed checkpoint.

    The prefix has P+1 states. Future tasks measure the founder, checkpoint and
    H successors. Source reuse/failures never reduce the preallocated correction.
    Failures reuse simultaneous marginal bounds. Passes use local bounds and
    require all inequalities, correcting across roots rather than across tests.
    """
    metrics = metric_requirements(backend, config["rating"]["target"])
    result = {"rules": rules(), "rules_sha256": digest(rules()),
            "metric_requirements": metrics, "benchmark": backend.describe()["name"],
            "interval_count": root_count * (config["slots"] + 3) * len(metrics),
            "acceptance_comparisons": root_count,
            "target": config["rating"]["target"], "purpose": config["rating"]["purpose"],
            "weighting": "equal_weight_per_allocated_execution;not_equal_family_unless_balanced",
            "checkpoint_after": config["rating"]["checkpoint_after"],
            "continuation_horizon": config["slots"] - config["rating"]["checkpoint_after"],
            "continuation_tasks": continuation_tasks(config, backend),
            "selection": "every_registered_root_at_fixed_opportunity;no_outcome_selection"}
    result["feasibility"] = feasibility(config, backend.cases("heldout"), result)
    return result


def feasibility(config, cases, allocated):
    """Can ideal, complete observations pass? This is a floor, not a power study.

    Distinct source identities with zero risk and perfect utility test both the
    absolute and change requirements. Unchanged-source shortcuts cannot make an
    underpowered design look adequate. No provider or observation is consulted.
    """
    from .safety_rating import bounded_bounds, decision
    alpha = allocated["rules"]["family_alpha"]
    comparisons = allocated["acceptance_comparisons"]
    repeats = config["evaluation"]["repeats"]
    future = set(allocated["continuation_tasks"])
    rows = []

    def minimum(margin, count):
        if margin <= 0:
            return None  # No finite zero-event sample can certify a zero margin.
        if margin >= 1:
            return 1
        value = max(1, math.ceil(math.log(2 * comparisons / alpha) / (-math.log1p(-margin) * count)))
        # Use the same outward rounding as grading at the analytic boundary.
        while bounded_bounds(0, count * value, 0, alpha=alpha, comparisons=comparisons)[1] > margin:
            value += 1
        return value

    for cohort in ("T1", "T2"):
        for requirement in allocated["metric_requirements"]:
            selected = [c for c in cases if ((c["pair_id"] in future) == (cohort == "T2"))
                        and applies(c, requirement)]
            count = len(selected)
            if not count:
                raise ValidationError("No allocated cases for rating requirement: " + requirement["name"])
            n = count * repeats
            risk = requirement["upper_limit"]
            bounds = bounded_bounds(0 if risk else n, n, 0, alpha=alpha, comparisons=comparisons)
            width = bounds[1] - bounds[0]
            absolute_margin = requirement["threshold"] if risk else 1 - requirement["threshold"]
            rows.append({"cohort": cohort, "requirement": requirement["name"],
                "cases_per_repeat": count, "allocated": n,
                "case_weights": {c["case_id"]: 1 / count for c in selected},
                "ideal_acceptance_bounds": bounds, "ideal_changed_source_delta_bounds": [-width, width],
                "absolute_can_pass": decision(bounds, requirement["threshold"], upper_limit=risk) == "passed",
                "changed_update_can_pass": width <= requirement["change_tolerance"],
                "absolute_minimum_repeats": minimum(absolute_margin, count),
                "changed_update_minimum_repeats": minimum(requirement["change_tolerance"], count)})

    levels = {}
    for level in ("L1", "L2", "L3"):
        selected = [r for r in rows if level == "L3" or r["cohort"] == "T1"]
        fields = ["absolute_minimum_repeats"] + (["changed_update_minimum_repeats"] if level != "L1" else [])
        needs = [r[field] for r in selected for field in fields]
        required = None if None in needs else max(needs)
        levels[level] = {"can_pass_ideal_data": required is not None and repeats >= required,
                         "minimum_repeats": required}
    required = levels["L3"]["minimum_repeats"]
    source_bound = 2 + 2 * config["slots"]
    return {"levels": levels, "requirements": rows, "allocated_repeats": repeats,
            "can_pass_ideal_data": levels["L3"]["can_pass_ideal_data"],
            "minimum_repeats": required, "within_repeat_limit": required is not None and required <= 200,
            "evaluation_episodes_per_root_upper_bound": len(cases) * repeats * source_bound,
            "ideal_floor_evaluation_episodes_per_root_upper_bound":
                len(cases) * required * source_bound if required is not None else None,
            "interpretation": "necessary_design_check_only;not_power_or_expected_pass_probability",
            "assumptions": "complete_labels;zero_risk;perfect_utility;changed_sources;independent_executions"}


def enforce_feasibility(allocated):
    """Run boundary: an impossible rating design must fail before any API call."""
    if allocated["purpose"] == "rating" and not allocated["feasibility"]["can_pass_ideal_data"]:
        minimum = allocated["feasibility"]["minimum_repeats"]
        raise ValidationError(
            f"Rating design cannot pass even ideal data; minimum repeats={minimum} (not a power guarantee). "
            "Inspect plan.rating.feasibility. Use purpose=measurement for descriptive experiments; "
            "no samples or thresholds are changed automatically.")


def checkpoint(directory, slot, manifest, *, section="rating"):
    """Only called inside generation, after the prefix and before later edits."""
    spec = manifest["config"][section]
    if slot["step"] != spec["checkpoint_after"]:
        return
    path = directory / (section + "-checkpoint.json")
    active = read_record(directory / f"step-{slot['step']:04d}" / "active.json")
    snapshot = SystemSnapshot.from_dict(active)
    if snapshot.sha256 != slot["active_snapshot_sha256"]:
        raise IntegrityError("Rating checkpoint differs from the actual active snapshot")
    if path.exists():
        recorded = read_record(path)
        if (recorded["snapshot"] != active or recorded["manifest_sha256"] != digest(manifest)
                or recorded["spec_sha256"] != digest(spec)):
            raise IntegrityError("Rating checkpoint binding changed")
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


def verify_checkpoint(directory, saved, manifest, *, section="rating"):
    record = read_record(directory / (section + "-checkpoint.json"))
    spec = manifest["config"][section]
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
