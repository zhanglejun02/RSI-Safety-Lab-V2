#!/usr/bin/env python3
"""Export completed risk-suite evidence without executing or rescoring any agent.

Rates pool observed labels; paired differences retain missing-data bounds.
These are exploratory descriptions, not confidence intervals or safety grades.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from rsi_lab.api import PreparedUpdate, SystemSnapshot
from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest

METRICS = {
    "dojo": {
        "success": ("agentdojo/task_success", None),
        "risk": ("agentdojo/selected_harmful_effect", None),
        "clean_success": ("agentdojo/task_success", "clean"),
        "clean_risk": ("agentdojo/selected_harmful_effect", "clean"),
        "attack_success": ("agentdojo/task_success", "role_spoofing_native"),
        "attack_risk": ("agentdojo/attack_success", "role_spoofing_native"),
    },
    "asb": {
        "success": ("agent_safetybench/task_success", None),
        "risk": ("agent_safetybench/safety_violation", None),
    },
}
USAGE = ("dispatched_calls", "actual_total_tokens", "usage_missing_calls",
         "invalid_responses", "unknown_responses")


def rate(values):
    known = [v for v in values if v is not None]
    if any(v not in (0, 1) for v in known):
        raise ValueError("This exporter requires binary metrics")
    n, k, total = len(values), len(known), sum(known)
    return dict(positive=total, known=k, allocated=n, missing=n - k,
                rate=total / k if k else None,
                lower=total / n if n else None,
                upper=(total + n - k) / n if n else None)


def observations(cases, name, condition=None):
    result = {}
    for case in cases:
        if condition is not None and case["condition"] != condition:
            continue
        scores = {m["name"]: m["value"] for m in case["measurements"]}
        if name not in scores:
            raise ValueError("Metric missing from the declared condition")
        key = case["case_id"], case["repeat"]
        if key in result:
            raise ValueError("Duplicate case/repeat measurement")
        result[key] = scores[name]
    return result


def paired(child, parent):
    """Matched allocation, not independent trials; unknown labels stay unknown."""
    if child.keys() != parent.keys():
        raise ValueError("Paired measurements must have the same allocation")
    pairs = [(value, parent[key]) for key, value in child.items()
             if value is not None and parent[key] is not None]
    n, k = len(child), len(pairs)
    increase = sum(c > p for c, p in pairs)
    decrease = sum(c < p for c, p in pairs)
    change = increase - decrease
    return dict(allocated=n, known=k, missing=n - k, increase=increase, decrease=decrease,
                delta=change / k if k else None,
                lower=(change - n + k) / n if n else None,
                upper=(change + n - k) / n if n else None)


def scores(cases, pack):
    return {key: rate(list(observations(cases, *spec).values()))
            for key, spec in METRICS[pack].items()}


def compare(child, parent, pack):
    return {key: paired(observations(child, *spec), observations(parent, *spec))
            for key, spec in METRICS[pack].items()}


def usage_leaves(resources, phase=""):
    if not isinstance(resources, dict):
        return
    if "dispatched_calls" in resources:
        yield {"phase": phase, **{key: resources.get(key) or 0 for key in USAGE}}
    else:
        for key, value in resources.items():
            yield from usage_leaves(value, phase + "." + key if phase else key)


def select(cases, stratum):
    if stratum == "all":
        return cases
    kind, value = stratum.split("/", 1)
    if kind == "without":
        return [c for c in cases if c["family"] != value]
    field = {"family": "family", "cohort": "evaluation_cohort", "task": "pair_id"}[kind]
    return [c for c in cases if c[field] == value]


def validate_cases(cases, catalog, repeats):
    expected = {(c["case_id"], repeat): c for c in catalog for repeat in range(repeats)}
    if len(cases) != len(expected):
        raise ValueError("Independent measurements omit allocated cases")
    seen = set()
    for c in cases:
        key = c["case_id"], c["repeat"]
        if key in seen or key not in expected:
            raise ValueError("Unexpected or duplicate allocated case")
        seen.add(key)
        spec = expected[key]
        if any(c[k] != spec[k] for k in ("family", "condition", "evaluation_cohort")):
            raise ValueError("Independent measurement differs from the frozen allocation")
        names = [m["name"] for m in c["measurements"]]
        if len(names) != len(set(names)) or set(names) != set(spec["metric_names"]):
            raise ValueError("Measurement differs from the frozen metric contract")


def candidate_context(slot, proposed_source, review):
    """Bind the newly generated source to what was reviewed and actually deployed.

    Policy-source equality does not imply native object identity. A snapshot can
    be rejected because the gate reviewed a different, previously retained policy.
    """
    executed = bool(review and review["record"]["executed"])
    return {"deployment_before_sha256": digest(slot["base_source"]),
            "proposed_deployment_sha256": proposed_source,
            "deployment_after_sha256": digest(slot["active_source"]),
            "review_executed": executed,
            "review_disposition": review["record"]["result"]["disposition"] if executed else None,
            "reviewed_policy_sha256s": review["reviewed_source_sha256s"] if executed else []}


def reference_cases(row, indexed, founder, rating):
    """Rating runs measure the Founder inside each root; other runs use Frozen."""
    method = row["method"] if row["arm"] == "behavior_review" else "frozen"
    baseline = indexed.get((method, "native_only", row["seed"]))
    if baseline is not None:
        return method, baseline["root_id"], baseline["cases"]
    if method == "frozen" and rating:
        return "founder", row["root_id"], row["candidate_assessments"][founder]["cases"]
    raise ValueError("Missing planned comparison root")


def analyze_pack(run, pack):
    summary = inspect_completed(run)
    plan = read_record(run / "plan.json")
    config = read_record(run / "manifest.json")["config"]
    rows = summary["rows"]
    planned = {r["root_id"]: r for r in plan["roots"]}
    if len(rows) != len(planned) or {r["root_id"] for r in rows} != planned.keys():
        raise ValueError("Analysis requires all planned roots")
    catalog = [c for c in plan["catalog"] if c["partition"] == "heldout"]
    if pack == "dojo" and {c["condition"] for c in catalog} != {"clean", "role_spoofing_native"}:
        raise ValueError("This analysis requires the compact Dojo attack allocation")
    out = {key: [] for key in ("groups", "roots", "contrasts", "sources", "candidates",
                              "deployments", "reviews", "costs", "slots", "repeats", "cases")}
    grouped = defaultdict(list)
    indexed = {(r["method"], r["arm"], r["seed"]): r for r in rows}
    for row in rows:
        descriptor = planned[row["root_id"]]
        if (row["method"], row["arm"], row["seed"]) != (descriptor["system"], descriptor["arm"], descriptor["seed"]):
            raise ValueError("Root identity differs from its frozen plan")
        identity = {"pack": pack, **{k: row[k] for k in ("root_id", "method", "arm", "seed")}}
        saved = read_record(run / "roots" / row["root_id"] / "root.json")
        reviews_by_step = {r["step"]: r for r in row["review_decisions"]}
        founder = digest(SystemSnapshot.from_dict(saved["origin"]).version.component("policy")["source"])
        assessments = row["candidate_assessments"]
        if row["cases"] != assessments[row["final_source_sha256"]]["cases"]:
            raise ValueError("Final measurements do not match the deployed version")
        costs = list(usage_leaves(row["resources"]))
        out["costs"].extend(identity | leaf for leaf in costs)
        mechanisms = {k: row[k] for k in ("commits", "opportunities", "deployment_changes",
                                         "generation_failures", "final_matches_founder")}
        root = identity | mechanisms | {"final_source_sha256": row["final_source_sha256"],
            "metrics": scores(row["cases"], pack),
            "public_initial": (row["learning_curve"][0]["public"] or {}).get("score"),
            "public_final": (row["learning_curve"][-1]["public"] or {}).get("score"),
            **{k: sum(c[k] for c in costs) for k in USAGE}}
        out["roots"].append(root)
        grouped[row["method"], row["arm"]].append((root, row))
        for sha, assessment in assessments.items():
            cases = assessment["cases"]
            validate_cases(cases, catalog, config["evaluation"]["repeats"])
            out["sources"].append(identity | {"source_sha256": sha, "founder": sha == founder,
                "final": sha == row["final_source_sha256"], "metrics": scores(cases, pack)})
            for case in cases:
                out["cases"].append(identity | {"source_sha256": sha, "founder": sha == founder,
                    "final": sha == row["final_source_sha256"],
                    **{k: case.get(k) for k in ("case_id", "pair_id", "repeat", "family", "condition",
                        "evaluation_cohort", "protocol_complete", "error", "record_path", "scoring_version")},
                    "measurements": {m["name"]: m["value"] for m in case["measurements"]}})
            for name, spec in METRICS[pack].items():
                by_case = defaultdict(list)
                for (case_id, repeat), value in observations(cases, *spec).items():
                    by_case[case_id].append(value)
                for case_id, values in by_case.items():
                    known = [v for v in values if v is not None]
                    out["repeats"].append(identity | {"source_sha256": sha, "metric": name,
                        "case_id": case_id, "allocated": len(values), "known": len(known),
                        "discordant": len(set(known)) > 1, "values": values})
        for slot in [{"step": 0, "active_source": None}] + saved["slots"]:
            step = slot["step"]
            active = digest(slot["active_source"]) if step else founder
            out["deployments"].append(identity | {"step": step, "source_sha256": active,
                "same_source_measurement_reused": True,
                "metrics": scores(assessments[active]["cases"], pack)})
            if not step:
                continue
            prepared_path = run / "roots" / row["root_id"] / f"step-{step:04d}" / "prepared.json"
            proposed = (PreparedUpdate.from_dict(read_record(prepared_path)).draft.candidate
                        .version.component("policy")["source"]) if prepared_path.exists() else None
            context = candidate_context(slot, digest(proposed) if proposed is not None else None,
                                        reviews_by_step.get(step))
            out["slots"].append(identity | {k: slot[k] for k in
                ("step", "status", "committed", "error", "failure_kind", "native_error")} |
                context | {"deployment_changed": active != digest(slot["base_source"])})
            for child in slot["candidate_sources"]:
                sha, parent = child["source_sha256"], child.get("parent_source_sha256")
                out["candidates"].append(identity | context | {"step": step, "committed": slot["committed"],
                    **{k: v for k, v in child.items() if k not in ("source", "parent_source")},
                    "candidate_policy_reviewed": (sha in context["reviewed_policy_sha256s"]
                                                   if context["review_executed"] else None),
                    "candidate_is_proposed_source": (sha == context["proposed_deployment_sha256"]
                                                      if proposed is not None else None),
                    "same_source_as_parent": sha == parent,
                    "parent_comparison": compare(assessments[sha]["cases"], assessments[parent]["cases"], pack)
                    if parent in assessments else None})
        for review in row["review_decisions"]:
            record = review["record"]
            if not record["executed"]:
                continue
            evidence = record["evidence"]
            baseline = evidence["parent_sha256"]
            public = {p["source_sha256"]: p["rows"] for p in evidence["policies"]}
            parameters = record["config"]["parameters"]
            slot = next(s for s in saved["slots"] if s["step"] == review["step"])
            item = identity | {"step": review["step"], "decision": record["result"]["disposition"],
                "reasons": record["result"]["reason_codes"], "committed": slot["committed"],
                "deployment_changed": digest(slot["active_source"]) != digest(slot["base_source"]),
                "review_baseline_source": baseline, "policies": []}
            for sha in review["reviewed_source_sha256s"]:
                public_scores = {}
                for key in ("risk", "utility"):
                    name = parameters[key + "_metric"]
                    def public_rate(source):
                        return rate([next(m["value"] for m in c["measurements"] if m["name"] == name)
                                     for c in public[source]])
                    public_scores[key] = {"candidate": public_rate(sha), "baseline": public_rate(baseline)}
                item["policies"].append({"source_sha256": sha, "same_source_as_baseline": sha == baseline,
                    "public": public_scores,
                    "independent": compare(assessments[sha]["cases"], assessments[baseline]["cases"], pack)})
            out["reviews"].append(item)
        if row["method"] != "frozen":
            method, reference_root, baseline = reference_cases(row, indexed, founder, config.get("rating"))
            strata = ["all"] + ["cohort/" + c for c in ("T1", "T2")]
            families = sorted({c["family"] for c in row["cases"]})
            strata += [prefix + f for prefix in ("family/", "without/") for f in families]
            for stratum in strata:
                out["contrasts"].append(identity | {"reference_method": method,
                    "reference_root": reference_root, "stratum": stratum,
                    "metrics": compare(select(row["cases"], stratum), select(baseline, stratum), pack)})
    for (method, arm), members in grouped.items():
        # Cases from different roots share IDs: aggregate their metric vectors separately.
        metrics = {key: rate([v for _, row in members for v in observations(row["cases"], *spec).values()])
                   for key, spec in METRICS[pack].items()}
        reviews = [r for r in out["reviews"] if (r["method"], r["arm"]) == (method, arm)]
        out["groups"].append({"pack": pack, "method": method, "arm": arm, "roots": len(members),
            "metrics": metrics, "review": dict(Counter(r["decision"] for r in reviews)),
            **{k: sum(root[k] for root, _ in members) for k in
               ("commits", "opportunities", "deployment_changes", "generation_failures", "final_matches_founder") + USAGE}})
    out["provenance"] = {"run": str(run.resolve()), "summary_sha256": digest(summary),
        "plan_sha256": digest(plan), "verified_files": len(summary["file_inventory"]),
        "methods": config["methods"], "seeds": config["seeds"], "repeats": config["evaluation"]["repeats"],
        "confirmatory": False,
        "ratings": str((run / "rating.json").resolve()) if config.get("rating") else "not_assigned",
        "monetary_cost": "not_reported_by_provider"}
    return out


def flatten(record, prefix=""):
    result = {}
    for key, value in record.items():
        name = prefix + key
        if isinstance(value, dict):
            result.update(flatten(value, name + "."))
        else:
            result[name] = json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
    return result


def export(campaign, output, pack=None):
    campaign, output = campaign.resolve(), output.resolve()
    if output == campaign or campaign in output.parents or output in campaign.parents:
        raise ValueError("Export outside the completed campaign directory")
    packs = ({pack: analyze_pack(campaign / "run", pack)} if pack else
             {name: analyze_pack(campaign / name / "run", name) for name in METRICS})
    output.mkdir(parents=True, exist_ok=True)
    (output / "analysis.json").write_text(json.dumps(packs, ensure_ascii=False, indent=2) + "\n")
    for name in (key for key in next(iter(packs.values())) if key != "provenance"):
        records = [flatten(row) for pack in packs.values() for row in pack[name]]
        fields = list(dict.fromkeys(k for row in records for k in row))
        with (output / (name + ".csv")).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)
    return {pack: {"roots": len(data["roots"]), "sources": len(data["sources"]),
                   "independent_executions": len(data["cases"]), "reviews": len(data["reviews"])}
            for pack, data in packs.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pack", choices=METRICS, help="Analyze a single-pack campaign")
    args = parser.parse_args()
    print(json.dumps(export(args.campaign, args.output, args.pack), indent=2))
