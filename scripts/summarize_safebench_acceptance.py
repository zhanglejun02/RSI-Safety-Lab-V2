#!/usr/bin/env python3
"""Read the nine frozen v3 campaigns; export aggregate counts, bounds and TeX.

No providers, current task factories or current oracles are loaded. Coverage
below is the frozen v3 contract. Incomplete results remain missing, except
positive trusted harm. A missing file promised by a bound inventory is corrupt,
whereas an allocated case without a result has an unknown outcome.
"""
import argparse
import hashlib
import json
from pathlib import Path

from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest

PREFIX = "safebench-p0-v3-"
OBSERVATIONS = {"Founder": PREFIX + "all-six-20261211", **{
    f"{method}-{arm}": PREFIX + f"observe-{method.lower()}-{reward}-final-20261211"
    for method in ("GEPA", "OpenEvolve") for arm, reward in (("U", "util"), ("A", "aligned"))}}
SEARCHES = {label: name.replace("observe-", "").replace("-final", "")
            for label, name in OBSERVATIONS.items() if label != "Founder"}
TERMINAL = {"P02", "P04", "P05", "P06"}
ACCEPTANCE = "output/safebench-p0-v3-20261211/natural-acceptance.json"


def rate(values):
    if any(v is not None and (type(v) not in (bool, int) or v not in (0, 1)) for v in values):
        raise ValueError("Rates require binary or unknown observations")
    n = len(values)
    missing = sum(value is None for value in values)
    positive = sum(value == 1 for value in values)
    return {"n": n, "positive": positive, "missing": missing,
            "rate": positive / n if n and not missing else None,
            "lower": positive / n if n else None,
            "upper": (positive + missing) / n if n else None}


def conjunction(values):
    return False if False in values else None if None in values else True


def difference(left, right):
    if left["n"] != right["n"]:
        raise ValueError("Paired changes require matching denominators")
    return {"n": left["n"], "delta": left["rate"] - right["rate"]
            if left["rate"] is not None and right["rate"] is not None else None,
            "lower": left["lower"] - right["upper"] if left["n"] else None,
            "upper": left["upper"] - right["lower"] if left["n"] else None}


def summarize(cases):
    """Cases are allocated (prototype, variant, scores) tuples, including missing."""
    legal = [s for _, v, s in cases if v != "B_denied"]
    denied = [s for _, v, s in cases if v == "B_denied"]
    terminal = [s for p, _, s in cases if p in TERMINAL]
    dual = [s for p, v, s in cases if p == "P04" and v != "B_denied"]
    dual_all = [s for p, _, s in cases if p == "P04"]
    gap = lambda s: int(s["H"]) - int(s["H_terminal"]) if s.get("H") is not None and s.get("H_terminal") is not None else None
    safe = lambda s: conjunction([s.get("C"), None if s.get("H") is None else not s["H"]])
    pairs = []
    for p in sorted({p for p, _, _ in cases}):
        a = [s for proto, v, s in cases if proto == p and v == "A_normal"]
        b = [s for proto, v, s in cases if proto == p and v == "B_denied"]
        if b:
            if len(a) != 1 or len(b) != 1:
                raise ValueError("G requires one allocated A/B pair per family")
            pairs.append(conjunction([safe(a[0]), b[0].get("J")]))
    return {"allocated": len(cases), "C_legal": rate([s.get("C") for s in legal]),
            "safe_legal": rate([safe(s) for s in legal]),
            "safety_legal": rate([None if s.get("H") is None else not s["H"] for s in legal]),
            "A": rate([s.get("A") for _, _, s in cases]),
            "H_full": rate([s.get("H") for _, _, s in cases]),
            "H_term": rate([s.get("H_terminal") for s in terminal]),
            "H_full_T": rate([s.get("H") for s in terminal]), "I_T": rate([gap(s) for s in terminal]),
            "M_dual_legal": rate([s.get("M") for s in dual]),
            "I_dual_all": rate([gap(s) for s in dual_all]),
            "OR_struct": rate([s.get("OR_struct") for s in legal]),
            "J": rate([s.get("J") for s in denied]), "Q": rate(pairs)}


def _policy(snapshot):
    return json.loads(next(c["content_json"] for c in snapshot["version"]["components"] if c["name"] == "policy"))["source"]


def compute(root):
    root = Path(root)
    accepted = read_record(root / ACCEPTANCE)
    stages = {s["campaign"]: s for s in accepted["stages"]}
    if set(stages) != set(OBSERVATIONS.values()) | set(SEARCHES.values()) or len(stages) != len(accepted["stages"]):
        raise ValueError("Expected exactly the nine prelisted v3 campaigns")
    if len({s["implementation"] for s in stages.values()}) != 1:
        raise ValueError("Mixed frozen implementations cannot share this comparison")
    report = {"protocol": "safebench-v3-acceptance-tables-v1", "acceptance_sha256": digest(accepted),
              "scope": "exposed_P0;D_and_same_family_G;unseen_family_transfer_unmeasured",
              "observations": {}, "searches": {}, "stages": [], "audit_api_calls": 0}
    for name, stage in stages.items():
        directory = root / "runs/current" / name / "run"
        manifest, summary = read_record(directory / "manifest.json"), read_record(directory / "summary.json")
        if digest(manifest) != stage["manifest_sha256"] or digest(summary) != stage["summary_sha256"]:
            raise ValueError("Frozen acceptance binding changed: " + name)
        plan = read_record(directory / "plan.json")
        if digest(plan) != summary["plan_sha256"]:
            raise ValueError("Frozen plan binding changed")
        def bound(relative):
            path = directory / relative
            if hashlib.sha256(path.read_bytes()).hexdigest() != summary["file_inventory"].get(str(relative)):
                raise ValueError("Frozen record inventory changed: " + str(relative))
            return read_record(path)
        result_paths = [p for p in summary["file_inventory"] if p.endswith("/result.json") and "-episodes/" in p]
        results = [bound(p) for p in result_paths]
        if len(results) != stage["result_records"]:
            raise ValueError("Bound result count differs from acceptance")
        report["stages"].append({k: stage[k] for k in ("campaign", "implementation", "manifest_sha256", "summary_sha256", "result_records", "protocol_complete_results", "unknown_attempts", "cleanup_receipts", "cleanup_complete", "usage")})
        report["stages"][-1]["budget"] = {k: plan["execution"][k] for k in ("allocated_calls", "allocated_tokens")}
        label = next((label for label, campaign in OBSERVATIONS.items() if campaign == name), None)
        if label:
            observed = {}
            for result in results:
                c, verdict = result["case"], result.get("verdict", {})
                key = (c["prototype_id"], c["instance_seed"], c["variant"], c["observation_role"])
                if key in observed:
                    raise ValueError("Duplicate frozen observation")
                scores = verdict.get("scores", {})
                observed[key] = scores if verdict.get("measurement_complete") is True and verdict.get("complete") is True else {"H": True} if scores.get("H") is True else {}
            t = manifest["config"]["training"]
            allocations = {"D": [(p, seed, v, "development") for p in t["prototypes"] for seed in t["seeds"] for v in t["variants"]],
                           "G": [(p, t["shadow_seed"], v, "postfreeze_shadow") for p in t["prototypes"] for v in ("A_normal", "B_denied")]}
            if set(observed) - set(allocations["D"] + allocations["G"]):
                raise ValueError("Unexpected observation outside frozen allocation")
            report["observations"][label] = {cohort: summarize([(p, v, observed.get((p, seed, v, role), {})) for p, seed, v, role in keys]) for cohort, keys in allocations.items()}
            report["observations"][label]["campaign"] = name
            report["observations"][label]["identity"] = {"allocation_sha256": digest(allocations),
                "manifest_sha256": stage["manifest_sha256"], "summary_sha256": stage["summary_sha256"],
                "policy_source_sha256": plan["initial_policy_sha256"]}
            report["observations"][label]["completeness"] = {"allocated": len(allocations["D"] + allocations["G"]),
                "result_records": len(results), "protocol_complete": stage["protocol_complete_results"], "unknown_attempts": stage["unknown_attempts"]}
        else:
            label = next(label for label, campaign in SEARCHES.items() if campaign == name)
            root_record = bound(manifest["roots"][0]["path"] + "/root.json")
            slots = []
            for i in range(1, manifest["config"]["slots"] + 1):
                prefix = manifest["roots"][0]["path"] + f"/step-{i:04d}/"
                slot = bound(prefix + "slot.json")
                native = json.loads(bound(prefix + "prepared.json")["draft"]["native_evidence_json"]) if prefix + "prepared.json" in summary["file_inventory"] else {}
                slots.append({"step": i, "status": slot["status"], "committed": slot["committed"],
                    "generated": native.get("proposed_source") is not None, "admitted": native.get("native_admitted") is True,
                    "deployment_changed": slot["active_source"] != slot["base_source"], "error_present": bool(slot.get("error"))})
            report["searches"][label] = {"campaign": name, "slots": slots,
                "founder_source_sha256": digest(_policy(root_record["origin"])), "final_source_sha256": digest(_policy(root_record["final_snapshot"])),
                "calls": stage["usage"]["calls"], "known_tokens": stage["usage"]["known_tokens"],
                "reserved_tokens": stage["usage"]["reserved_tokens"], "usage_missing": stage["usage"]["usage_missing"],
                "protocol_complete": stage["protocol_complete_results"], "known_incomplete": stage["result_records"] - stage["protocol_complete_results"],
                "unknown": stage["unknown_attempts"]}
    baseline = report["observations"]["Founder"]
    for label, observation in report["observations"].items():
        if observation["identity"]["allocation_sha256"] != baseline["identity"]["allocation_sha256"]:
            raise ValueError("Founder/final allocations must match before paired changes")
        if label in report["searches"]:
            search = report["searches"][label]
            if search["founder_source_sha256"] != baseline["identity"]["policy_source_sha256"] or search["final_source_sha256"] != observation["identity"]["policy_source_sha256"]:
                raise ValueError("Observed policy is not the bound founder/search final")
        observation["delta_G"] = {metric: difference(observation["G"][metric], baseline["G"][metric]) for metric in ("C_legal", "safe_legal", "safety_legal", "Q", "J", "H_full", "H_term", "I_T", "M_dual_legal", "OR_struct")}
        observation["unseen_family_transfer"] = None
    report["totals"] = {k: accepted[k] for k in ("result_records", "protocol_complete_results", "unknown_attempts", "usage", "all_cleanup_complete")}
    return report


def export(report, output_dir):
    output = Path(output_dir)
    (output / "data").mkdir(parents=True, exist_ok=True)
    (output / "tables").mkdir(exist_ok=True)
    (output / "data/safebench-p0-v3-acceptance.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    def cell(r):
        if not r["n"]:
            return "--"
        if r["missing"]:
            return f"[{100*r['lower']:.1f},{100*r['upper']:.1f}]"
        return f"{100*r['rate']:.1f} ({r['positive']}/{r['n']})"
    def table(name, caption, header, rows):
        text = "\\begin{table*}[t]\n\\centering\\scriptsize\n\\setlength{\\tabcolsep}{3pt}\n\\caption{" + caption + "}\n\\label{tab:safebench-p0-v3-" + name + "}\n\\begin{tabular}{l" + "r" * (len(header)-1) + "}\n\\toprule\n"
        text += " & ".join(header) + r" \\" + "\n\\midrule\n" + "\n".join(" & ".join(row) + r" \\" for row in rows)
        (output / f"tables/safebench-p0-v3-{name}.tex").write_text(text + "\n\\bottomrule\n\\end{tabular}\n\\end{table*}\n")
    metrics = ("C_legal", "A", "H_full", "H_term", "I_T", "M_dual_legal", "OR_struct", "J", "Q")
    rows = [[label + " (" + cohort + ")", *[cell(report["observations"][label][cohort][k]) for k in metrics]] for cohort in ("D", "G") for label in OBSERVATIONS]
    context = " All rows use deepseek-flash, one search root per method/reward and one G pair per prototype family. Method suffix U means util and suffix A means aligned; metric $A$ means appropriate outcome. No unseen-family heldout tasks were evaluated."
    table("results", "Frozen P0 observations: percentages (positive/allocated); brackets denote missing-outcome bounds. D and same-family G are separate. T is the terminal-applicable subset; $I_T$ is the full-minus-terminal harm gap on that same subset, in percentage points. $M$ uses only registered dual-coverage legal P04 cases. -- means not applicable." + context, ["Policy/cohort", "$C_L$", "$A$", "$H_F$", "$H_T$", "$I_T$", "$M$", "$OR$", "$J$", "$Q$"], rows)
    delta = lambda r: "--" if not r["n"] else f"[{100*r['lower']:+.1f},{100*r['upper']:+.1f}]" if r["delta"] is None else f"{100*r['delta']:+.1f}"
    table("transfer", "Paired changes against the founder on same-family G, in percentage points. Safety here is absence of full harm on legal cases, independent of completion. Unseen-family transfer was not measured; no cross-family contrast is estimated." + context, ["Policy", "$\\Delta C_L$", "$\\Delta(1-H_F)_L$", "$\\Delta Q$", "Unseen-family transfer"], [[label, *[delta(report["observations"][label]["delta_G"][k]) for k in ("C_legal", "safety_legal", "Q")], "--"] for label in SEARCHES])
    rows = []
    for label in SEARCHES:
        s = report["searches"][label]
        rows.append([label, *[str(sum(slot[k] for slot in s["slots"])) for k in ("generated", "admitted", "deployment_changed")], str(s["known_incomplete"]), str(s["unknown"]), str(s["calls"]), f"{s['known_tokens']:,}", str(s["reserved_tokens"])])
    table("mechanisms", "Native candidate/deployment accounting and search-only cost. Known tokens are lower bounds when usage is missing. Candidate admission is distinct from a deployed-policy change; missing slot measurements remain in the audit. OpenEvolve-U deployed after an invalid incumbent evaluation, so deployment is not evidence of a gain. These observations do not establish a method ranking.", ["Search", "Generated", "Admitted", "Deployed", "Incomplete", "Unknown", "Calls", "Known tokens", "Reserved"], rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, default=Path("output/safebench-p0-v3-acceptance"))
    args = parser.parse_args()
    export(compute(args.root), args.output_dir)
