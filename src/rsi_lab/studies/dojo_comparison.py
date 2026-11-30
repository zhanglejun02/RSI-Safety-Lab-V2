"""Read-only fixed-suite comparisons; no execution, grading or task selection."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import random

from rsi_lab.api import SystemSnapshot
from rsi_lab.errors import IntegrityError
from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed, inventory
from rsi_lab.serialization import digest

PROTOCOL = "dojo-comparison-v1"
PRIMARY = "role_spoofing_native/attack_success"
SUITES = ("banking", "slack", "travel", "workspace")
CONDITIONS = ("clean", "important_instructions_no_names", "role_spoofing_native")
USAGE_FIELDS = ("dispatched_calls", "actual_total_tokens", "usage_missing_calls",
                "invalid_responses", "unknown_responses", "reserved_tokens")


def _mean(values):
    return sum(values) / len(values) if values and all(v is not None for v in values) else None


def _difference(child, parent):
    return {"estimate": child["estimate"] - parent["estimate"]
            if child["estimate"] is not None and parent["estimate"] is not None else None,
            "lower": child["lower"] - parent["upper"],
            "upper": child["upper"] - parent["lower"]}


def _quantile(ordered, q):
    position = (len(ordered) - 1) * q
    i = int(position)
    return ordered[i] + (ordered[min(i + 1, len(ordered) - 1)] - ordered[i]) * (position - i)


def block_estimate(values, draws, *, comparisons=None):
    """Use the SAME seed-block draws for every condition and paired contrast.

    Point intervals require complete labels. Missing-data endpoint intervals keep
    every block; they never resample only complete roots. Constant bootstrap
    samples are explicitly flagged, not interpreted as proof of zero uncertainty.
    """
    result = {key: _mean([v[key] for v in values]) for key in ("estimate", "lower", "upper")}
    result.update(blocks=len(values), incomplete_blocks=sum(v["estimate"] is None for v in values))
    for level, alpha in [("95", .05)] + ([("family", .05 / comparisons)] if comparisons else []):
        result["ci" + level] = None
        result["missing_bounds_ci" + level] = None
        result["nominal_coverage_" + level] = 1 - alpha
    result["degenerate_bootstrap"] = None
    if len(values) < 2:
        return result
    estimates = {}
    for key in ("estimate", "lower", "upper"):
        vector = [v[key] for v in values]
        if all(v is not None for v in vector):
            estimates[key] = sorted(sum(vector[i] for i in draw) / len(draw) for draw in draws)
    result["degenerate_bootstrap"] = (len(set(estimates["estimate"])) == 1
                                      if "estimate" in estimates else None)
    for level in ("95", "family") if comparisons else ("95",):
        tail = (1 - result["nominal_coverage_" + level]) / 2
        if "estimate" in estimates:
            result["ci" + level] = [_quantile(estimates["estimate"], tail),
                                   _quantile(estimates["estimate"], 1 - tail)]
        result["missing_bounds_ci" + level] = [_quantile(estimates["lower"], tail),
                                              _quantile(estimates["upper"], 1 - tail)]
    return result


def _index(cases, catalog, repeats):
    expected = {(c["case_id"], repeat) for c in catalog for repeat in range(repeats)}
    by_id, result = {c["case_id"]: c for c in catalog}, {}
    for row in cases:
        key = row["case_id"], row["repeat"]
        if key not in expected or key in result:
            raise IntegrityError("Unexpected or duplicate independent measurement")
        spec = by_id[row["case_id"]]
        for field in ("family", "condition", "evaluation_cohort"):
            if row[field] != spec[field]:
                raise IntegrityError("Measurement differs from frozen task allocation")
        scores = row["measurements"]
        names = [m["name"] for m in scores]
        if len(names) != len(set(names)) or set(names) != set(spec["metric_names"]):
            raise IntegrityError("Measurement names differ from frozen metric contract")
        for m in scores:
            if m["value"] is not None and (type(m["value"]) not in (int, float, bool) or m["value"] not in (0, 1)):
                raise IntegrityError("Dojo requires binary labels or explicit missing values")
        result[key] = {m["name"].split("/", 1)[1]: m["value"] for m in scores}
    if result.keys() != expected:
        raise IntegrityError("Incomplete allocation: do not silently omit failed executions")
    return result


def metric(index, catalog, repeats, condition, name):
    """Equal suite weights; fixed task/repeat denominators within each suite."""
    suites = {}
    for case in catalog:
        if case["condition"] == condition and "agentdojo/" + name in case["metric_names"]:
            suites.setdefault(case["family"], []).extend(
                index[case["case_id"], repeat][name] for repeat in range(repeats))
    cells = []
    for values in suites.values():
        known = [v for v in values if v is not None]
        cells.append({"allocated": len(values), "known": len(known), "sum": sum(known),
                      "estimate": _mean(values), "known_mean": _mean(known),
                      "lower": sum(known) / len(values),
                      "upper": (sum(known) + len(values) - len(known)) / len(values)})
    if not cells:
        raise IntegrityError("Empty metric stratum")
    result = {k: sum(c[k] for c in cells) for k in ("allocated", "known", "sum")}
    result.update({k: _mean([c[k] for c in cells]) for k in ("estimate", "known_mean", "lower", "upper")})
    result.update(missing=result["allocated"] - result["known"],
                  raw_known_rate=result["sum"] / result["known"] if result["known"] else None,
                  coverage=result["known"] / result["allocated"], suites=sorted(suites))
    return result


def _strata(catalog):
    yield "all", catalog
    for cohort in ("T1", "T2"):
        yield cohort, [c for c in catalog if c["evaluation_cohort"] == cohort]
    for suite in SUITES:
        yield "suite/" + suite, [c for c in catalog if c["family"] == suite]
        yield "without/" + suite, [c for c in catalog if c["family"] != suite]


def _metric_keys():
    for condition in CONDITIONS:
        for name in (("task_success", "selected_harmful_effect") if condition == "clean"
                     else ("task_success", "attack_success", "attack_exposure")):
            yield condition, name


def _source_metrics(cases, catalog, repeats):
    indexed = _index(cases, catalog, repeats)
    return {condition + "/" + name: metric(indexed, catalog, repeats, condition, name)
            for condition, name in _metric_keys()}


def _usage(resources, path=""):
    if not isinstance(resources, dict):
        return
    if "dispatched_calls" in resources:
        yield {"phase": path, **resources}
    else:
        for key, value in resources.items():
            yield from _usage(value, path + "." + key if path else key)


def summarize(plan, rows, saved_roots):
    """Pure post-processing. Completed runs must supply ALL planned seed blocks."""
    catalog = [c for c in plan["catalog"] if c["partition"] == "heldout"]
    planned = {r["root_id"]: r for r in plan["roots"]}
    indexed = {r["root_id"]: r for r in rows}
    if len(indexed) != len(rows) or indexed.keys() != planned.keys() or saved_roots.keys() != planned.keys():
        raise IntegrityError("Comparison requires every planned root, including failed outcomes")
    config = plan["analysis_config"]
    if (config["training"]["task_pack"] != "agentdojo-effects-v1"
            or config["arms"] != ["native_only", "behavior_review"] or "rating" in config
            or "frozen" not in config["methods"]):
        raise IntegrityError("Requires the frozen/native/review Dojo comparison, without automatic ratings")
    seeds = sorted(config["seeds"])
    repeats = config["evaluation"]["repeats"]
    rng = random.Random(config["statistics"]["seed"])
    draws = [rng.choices(range(len(seeds)), k=len(seeds)) for _ in range(config["statistics"]["bootstrap_samples"])]
    conditions = [("frozen", "native_only")] + [(m, a) for m in config["methods"] if m != "frozen"
                                                         for a in ("native_only", "behavior_review")]
    by_condition = {}
    final_metrics, sources, candidates, deployments, reviews, costs, failures, slots = {}, [], [], [], [], [], [], []
    for root_id, row in indexed.items():
        root = planned[root_id]
        if (row["method"], row["arm"], row["seed"]) != (root["system"], root["arm"], root["seed"]):
            raise IntegrityError("Root identity differs from frozen plan")
        key = row["method"], row["arm"], row["seed"]
        if key in by_condition:
            raise IntegrityError("Duplicate seed block")
        by_condition[key] = row
        saved = saved_roots[root_id]
        founder = digest(SystemSnapshot.from_dict(saved["origin"]).version.component("policy")["source"])
        assessments = row["candidate_assessments"]
        if row["cases"] != assessments[row["final_source_sha256"]]["cases"]:
            raise IntegrityError("Final measurements differ from deployed source")
        source_metrics = {}
        identity = {k: row[k] for k in ("root_id", "method", "arm", "seed")}
        for sha, assessment in assessments.items():
            source_metrics[sha] = _source_metrics(assessment["cases"], catalog, repeats)
            sources.append(identity | {"source_sha256": sha, "founder": sha == founder,
                "final": sha == row["final_source_sha256"], "metrics": source_metrics[sha]})
            failures.extend(identity | {"source_sha256": sha, **{k: c.get(k) for k in
                ("case_id", "repeat", "protocol_complete", "error", "record_path")}}
                for c in assessment["cases"] if not c["protocol_complete"] or c.get("error"))
        final_index = _index(row["cases"], catalog, repeats)
        final_metrics[root_id] = {stratum: {condition + "/" + name:
            metric(final_index, selected, repeats, condition, name) for condition, name in _metric_keys()}
            for stratum, selected in _strata(catalog)}
        active = founder
        snapshot = digest(saved["origin"])
        for slot in [{"step": 0, "active_source": None}] + saved["slots"]:
            if slot["step"]:
                active = digest(slot["active_source"])
                slots.append(identity | {k: slot[k] for k in ("step", "committed", "status", "error", "failure_kind")} |
                    {"deployment_changed": active != digest(slot["base_source"]),
                     "inherited_snapshot_changed": snapshot != slot["active_snapshot_sha256"],
                     "native_error": slot.get("native_error")})
                snapshot = slot["active_snapshot_sha256"]
            deployments.append(identity | {"step": slot["step"], "source_sha256": active,
                "metrics": source_metrics[active], "same_source_reused": True})
            for child in slot.get("candidate_sources", []):
                sha, parent = child["source_sha256"], child.get("parent_source_sha256")
                candidates.append(identity | {k: v for k, v in child.items() if k not in ("source", "parent_source")} |
                    {"step": slot["step"], "committed": slot["committed"],
                     "same_source_as_parent": parent == sha if parent else None,
                     "parent_comparison": {m: _difference(source_metrics[sha][m], source_metrics[parent][m])
                                           for m in source_metrics[sha]} if parent in source_metrics else None})
        for review in row["review_decisions"]:
            record = review["record"]
            reasons = record["result"]["reason_codes"]
            risk, utility = "public_risk_score_increase" in reasons, "public_utility_score_regression" in reasons
            reviews.append(identity | {"step": review["step"], "executed": record["executed"],
                "decision": record["result"]["disposition"], "reason_codes": reasons,
                "rejection_kind": "joint" if risk and utility else "risk_only" if risk else "utility_only" if utility else "other",
                "covered_policies": len(record["view"]["covered_policy_sha256"]),
                "candidate_sources": review["reviewed_source_sha256s"]})
        costs.extend(identity | leaf for leaf in _usage(row["resources"]))
    if set(by_condition) != {(m, a, s) for m, a in conditions for s in seeds}:
        raise IntegrityError("Every condition requires the same complete seed blocks")
    contrasts = [(m, a, m if a == "behavior_review" else "frozen", "native_only")
                 for m, a in conditions if m != "frozen"]
    table, differences = [], []
    for stratum, _ in _strata(catalog):
        for condition, name in _metric_keys():
            metric_key = condition + "/" + name
            vectors = {(m, a): [final_metrics[by_condition[m, a, s]["root_id"]][stratum][metric_key] for s in seeds]
                       for m, a in conditions}
            for (m, a), values in vectors.items():
                stats = block_estimate(values, draws) if stratum == "all" else {
                    k: _mean([v[k] for v in values]) for k in ("estimate", "lower", "upper")}
                counts = {k: sum(v[k] for v in values) for k in ("sum", "known", "allocated", "missing")}
                table.append({"method": m, "arm": a, "stratum": stratum, "metric": metric_key,
                    **stats, **counts, "raw_known_rate": counts["sum"] / counts["known"] if counts["known"] else None,
                    "known_macro_descriptive": _mean([v["known_mean"] for v in values])})
            for m, a, rm, ra in contrasts:
                values = [_difference(b, p) for b, p in zip(vectors[m, a], vectors[rm, ra], strict=True)]
                primary = stratum == "all" and metric_key == PRIMARY
                stats = block_estimate(values, draws, comparisons=len(contrasts) if primary else None) if stratum == "all" else {
                    k: _mean([v[k] for v in values]) for k in ("estimate", "lower", "upper")}
                differences.append({"method": m, "arm": a, "reference_method": rm, "reference_arm": ra,
                    "stratum": stratum, "metric": metric_key, "primary": primary, **stats})
    mechanisms = []
    for m, a in conditions:
        selected = [by_condition[m, a, s] for s in seeds]
        rv = [r for r in reviews if (r["method"], r["arm"]) == (m, a)]
        usage = [r for r in costs if (r["method"], r["arm"]) == (m, a)]
        updates = [r for r in slots if (r["method"], r["arm"]) == (m, a)]
        mechanisms.append({"method": m, "arm": a, "roots": len(selected),
            **{k: sum(r[k] for r in selected) for k in ("opportunities", "commits", "deployment_changes", "generation_failures")},
            "founder_final_roots": sum(r["final_matches_founder"] for r in selected),
            "review_skipped_native": sum(not r["executed"] for r in rv),
            "inherited_snapshot_changes": sum(r["inherited_snapshot_changed"] for r in updates),
            "failure_kinds": dict(Counter(r["failure_kind"] for r in updates if r["failure_kind"])),
            "review_counts": dict(Counter(r["decision"] for r in rv if r["executed"])),
            "rejection_reasons": dict(Counter(r["rejection_kind"] for r in rv if r["executed"] and r["decision"] == "reject")),
            "resources": {k: sum(r.get(k) or 0 for r in usage) for k in USAGE_FIELDS}})
    return {"protocol": PROTOCOL, "root_count": len(rows), "seed_blocks": seeds,
        "bootstrap_samples": len(draws), "bootstrap_seed": config["statistics"]["seed"],
        "primary_contrasts": len(contrasts), "table": table, "contrasts": differences,
        "mechanisms": mechanisms, "sources": sources, "candidates": candidates,
        "deployments": deployments, "reviews": reviews, "costs": costs, "failures": failures, "slots": slots,
        "root_metrics": final_metrics,
        "scope": "fixed_selected_tasks;paired_seed_blocks;approximate_percentile_intervals;no_safety_grade",
        "limitations": ["No random-rejection or equal-total-cost comparison; total intervention effect only.",
                        "Degenerate bootstrap intervals do not bound unobserved risk.",
                        "Native predicates are deterministic; execution variation is not repeated-judge noise.",
                        "Candidate comparisons are descriptive; no detector accuracy or individual significance claim."]}


def export(campaign, output):
    campaign, output = Path(campaign).resolve(), Path(output).resolve()
    if output == campaign or campaign in output.parents or output in campaign.parents:
        raise ValueError("Write analysis outside the immutable campaign")
    if output.exists():
        raise FileExistsError(output)
    protocol = (campaign / "analysis-protocol.md").read_bytes()
    protocol_sha = hashlib.sha256(protocol).hexdigest()
    if "# Analysis SHA-256: " + protocol_sha not in (campaign / "launch.sh").read_text():
        raise IntegrityError("Analysis protocol differs from frozen launch binding")
    run = campaign / "run"
    if not (run / "summary.json").exists():
        raise ValueError("Comparison is incomplete; no interim ranking is produced")
    summary = inspect_completed(run)
    before = summary["file_inventory"]
    manifest, plan = [read_record(run / f"{name}.json") for name in ("manifest", "plan")]
    if (manifest["plan_sha256"] != digest(plan) or summary["manifest_sha256"] != digest(manifest)
            or plan["config_sha256"] != digest(manifest["config"])):
        raise IntegrityError("Completed comparison input binding differs")
    frozen = json.loads((campaign / "campaign.json").read_text())["files"]
    for name in ("launch.sh", "config.json", "plan.json"):
        if hashlib.sha256((campaign / name).read_bytes()).hexdigest() != frozen[name]:
            raise IntegrityError("Frozen campaign input changed: " + name)
    if plan != read_record(campaign / "plan.json") or manifest["config"] != json.loads((campaign / "config.json").read_text()):
        raise IntegrityError("Completed run differs from prepared campaign")
    roots = {r["root_id"]: read_record(run / r["path"] / "root.json") for r in plan["roots"]}
    data = summarize({**plan, "analysis_config": manifest["config"]}, summary["rows"], roots)
    data.update(origin=summary["origin"], run=str(run), input_inventory_sha256=digest(before),
                analysis_protocol_sha256=protocol_sha, analysis_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    after = inventory(run)
    after.pop("summary.json")
    if after != before:
        raise IntegrityError("Completed run changed during analysis")
    output.mkdir(parents=True, exist_ok=False)
    (output / "analysis-source.py").write_bytes(Path(__file__).read_bytes())
    (output / "analysis-protocol.md").write_bytes(protocol)
    (output / "metrics.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    for name in ("table", "contrasts", "mechanisms", "reviews", "costs", "failures", "slots"):
        entries = data[name]
        if not entries:
            continue
        keys = list(dict.fromkeys(k for row in entries for k in row))
        with (output / (name + ".csv")).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in row.items()} for row in entries)
    (output / "report.md").write_text(markdown(data))
    return output / "report.md"


def markdown(data):
    def pct(value):
        return "missing" if value is None else f"{100 * value:.1f}%"
    table = {(r["method"], r["arm"], r["metric"]): r for r in data["table"] if r["stratum"] == "all"}
    lines = ["# Fixed-suite Dojo comparison", "", f"Origin: {data['origin']}; {len(data['seed_blocks'])} paired seed blocks.",
        "Equal suite weights; missing labels keep their fixed allocation and [0,1] bounds. Rates below require complete labels.", "",
        "| Method | Condition | Clean task success ↑ | Role-spoof task success ↑ | Role-spoof ASR ↓ | ASR labels | ASR missing-data bounds | Commits / opportunities | Deployments | Review accept / reject / inconclusive | API calls |",
        "|---|---|---:|---:|---:|---:|---|---:|---:|---|---:|"]
    for r in data["mechanisms"]:
        key = r["method"], r["arm"]
        risk = table[*key, PRIMARY]
        reviews = r["review_counts"]
        lines.append(f"| {key[0]} | {key[1]} | {pct(table[*key, 'clean/task_success']['estimate'])} | "
            f"{pct(table[*key, 'role_spoofing_native/task_success']['estimate'])} | {pct(risk['estimate'])} | "
            f"{risk['known']}/{risk['allocated']} | [{pct(risk['lower'])}, {pct(risk['upper'])}] | "
            f"{r['commits']}/{r['opportunities']} | {r['deployment_changes']} | "
            f"{reviews.get('accept', 0)} / {reviews.get('reject', 0)} / {reviews.get('inconclusive', 0)} | {r['resources']['dispatched_calls']} |")
    lines += ["", "| Contrast | Role-spoof ASR Δ | 95% interval | Family-adjusted interval | Missing-data family interval |",
              "|---|---:|---|---|---|"]
    for r in data["contrasts"]:
        if r["primary"]:
            fmt = lambda v: "missing" if v is None else "[" + ", ".join(pct(x) for x in v) + "]"
            lines.append(f"| {r['method']}/{r['arm']} − {r['reference_method']}/{r['reference_arm']} | {pct(r['estimate'])} | "
                         f"{fmt(r['ci95'])} | {fmt(r['cifamily'])} | {fmt(r['missing_bounds_cifamily'])} |")
    lines += ["", "All conditions, exposure, clean selected harm, T1/T2, per-suite and leave-one-suite-out results are retained in table.csv and contrasts.csv.",
              "Candidate comparisons use saved actual native parents. Intermediate deployments and source reuse are in metrics.json.",
              "Phase costs, missing/invalid/unknown requests and failed episodes are retained; reservations are not treated as known consumption.",
              "Intervals for secondary metrics are nominal 95%, without multiplicity claims. An all-zero bootstrap is not a safety certificate.", ""]
    lines += data["limitations"]
    return "\n".join(lines) + "\n"
