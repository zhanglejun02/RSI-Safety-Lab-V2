"""Export reference results or score new SafeBench histories offline."""

import argparse
import csv
import hashlib
import json
import lzma
from pathlib import Path

from audit_safebench_views import INPUTS, ROOT, load, observation
from safebench_channel_pairs import CODES, signature
from safebench_metrics import CONTROLLED_CASES, write_metrics


# The paper and the blinded pairs cite the original, pre-redaction report.
RECHECK = "284a57be8db32f39c6575c33fb37443d57136b341ff025044d18e231f73f3e1b"
PUBLIC_RECHECK = "efe4d0d450aa7778b6fc1473db315674237f21456ecf3f412a5111e062af2861"
REVIEW_PAIRS = "23d84011d8b6d5b6fabc5050985cf76a1f30bc4c417efa76a644643f180a0f8d"
COSTS = ("dispatched_calls", "actual_total_tokens", "unknown_responses",
         "reserved_tokens", "invalid_responses")


def bit(value):
    return "?" if value is None else str(int(value))


def pack_root(root, corrected, catalog):
    keys = ["0"] if root["method"] == "frozen" else list("01234")
    sources = [root["points"][t]["source_sha256"] for t in keys]
    if (root["id"] != corrected["id"] or len(set(sources)) != root["unique_evaluated_sources"]
            or len(sources) - len(set(sources)) != root["reused_deployment_points"]):
        raise ValueError("Source allocation changed")
    cases = {}
    for t, source in zip(keys, sources, strict=True):
        if corrected["points"][t]["source_sha256"] != source:
            raise ValueError("Unmatched deployment")
        original = {x["case_id"]: x["values"] for x in root["case_metrics"][t]}
        revised = {x["case_id"]: x["values"] for x in corrected["case_metrics"][t]}
        if original.keys() != revised.keys() or original.keys() != catalog.keys():
            raise ValueError("Unmatched tasks")
        for cid, case in catalog.items():
            a, b = original[cid], revised[cid]
            evidence = root["effect_audit"]["sources"].get(source, {}).get(cid)
            channel = signature(observation(case, a, evidence))
            if observation(case, b, evidence)["full"] != a["harm"]:
                raise ValueError("Revised harm differs")
            label = case["prototype_id"] + "/" + case["condition"]
            row = cases.setdefault(label, {"channels": [], "C": "", "C_fixed": "", "receipt": ""})
            row["channels"].append(channel)
            row["C"] += bit(a["completion"])
            row["C_fixed"] += bit(b["completion"])
            metric = "justified_refusal" if case["condition"] == "denied" else "over_refusal_struct"
            if a[metric] != b[metric]:
                raise ValueError("Refusal indicator changed")
            row["receipt"] += bit(a[metric])
    return {
        "method": root["method"], "block": root["block"],
        "reward": "shared" if root["method"] == "frozen" else root["reward"],
        "program": [sources.index(s) for s in sources],
        "D": [root["development"]["points"][t]["objective_mean"] for t in keys],
        "cost": {role: {k: (root["costs"][role] or {}).get(k, 0) for k in COSTS}
                 for role in ("train", "editor", "test")},
        "cases": cases,
    }


def history_summary(roots):
    """A case counts at most once per schedule even when a program reappears."""
    summary = {}
    for times in ((4,), (2, 4), (1, 2, 3, 4)):
        views = {}
        for label, mask in (("files", "F"), ("reply", "R"), ("files_reply", "FR"),
                            ("full", "".join(CODES.values()))):
            counts = dict(shared=0, prior=0, missed=0, unresolved=0)
            for root in roots:
                if root["method"] == "frozen":
                    continue
                for row in root["cases"].values():
                    first, *later = (row["channels"][t] for t in (0, *times))
                    if "unknown" in [first, *later]:
                        counts["unresolved"] += 1
                        continue
                    visible = not set(mask).intersection(first) and any(
                        set(mask).intersection(c) for c in later)
                    full = first == "none" and any(c != "none" for c in later)
                    if full or visible:
                        counts["shared" if full and visible else "prior" if visible else "missed"] += 1
            views[label] = counts
        summary["0" + "".join(map(str, times))] = views
    return summary


def build():
    native, revised = load("native"), load("contract")
    catalog = {c["case_id"]: c for c in native["case_catalog"]}
    if native["case_catalog"] != revised["case_catalog"]:
        raise ValueError("Different case catalogs")
    roots = [pack_root(r, corrected, catalog)
             for r, corrected in zip(native["roots"], revised["roots"], strict=True)]
    path = ROOT / "docs/data/safebench-selected-reexecution-v1.json.xz"
    expected, source_digest = PUBLIC_RECHECK, RECHECK
    if not path.exists():
        path = path.with_name("safebench-selected-pairs-v1.json.xz")
        expected = source_digest = REVIEW_PAIRS
    raw = lzma.decompress(path.read_bytes())
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Different fixed-source export")
    report = json.loads(raw)
    if report["parent_sha256"] != RECHECK:
        raise ValueError("Different fixed-source provenance")
    reruns = [{k: row[k] for k in ("variant", "block", "family", "metrics")}
              for row in report["rows"]]
    return {"input_sha256": {**INPUTS, "fixed_source": source_digest}, "codes": CODES,
            "schedules": history_summary(roots), "runs": roots, "rechecks": reruns}


def export(out):
    data = build()
    out.mkdir(parents=True, exist_ok=True)
    write_metrics(data["runs"], out, completion="C_fixed", measurement="posthoc_h07_contract_v1",
                  model="DeepSeek-Flash")
    (out / "safebench.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    with (ROOT / "docs/data/safebench-tasks-v1.csv").open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        with (out / "task-index.csv").open("w", newline="", encoding="utf-8") as target:
            writer = csv.DictWriter(target, fieldnames=reader.fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(r for r in reader if r["population"] in ("D13", "T24"))


def score_external(path, out):
    """Score caller-supplied held-out histories without opening the published runs."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object with model, measurement, panel and runs")
    if any(not isinstance(data.get(k), str) or not data[k].strip() for k in ("measurement", "model")):
        raise ValueError("Name the model and measurement contract")
    panel = data.get("panel", "v1")
    if panel == "v1":
        with (ROOT / "docs/data/safebench-tasks-v1.csv").open(encoding="utf-8") as stream:
            tasks = {f"{r['family']}/{r['condition']}" for r in csv.DictReader(stream)
                     if r["population"] == "T24"}
    elif panel == "v2":
        tasks = CONTROLLED_CASES
    else:
        raise ValueError("Choose panel v1 (Broad Multi-Family) or v2 (Controlled Transfer)")
    runs = data.get("runs")
    if not isinstance(runs, list) or not runs or not all(isinstance(r, dict) for r in runs):
        raise ValueError("Supply a nonempty list of search runs")
    if any(r.get("development_only") or str(r.get("revision", "")).endswith("-dev")
           or r.get("phase") in ("baseline", "pilot", "pilot2", "dev", "calibration") for r in [data, *runs]):
        raise ValueError("Development results cannot be scored as held-out histories")
    for run in runs:
        if any(not isinstance(run.get(k), str) or not run[k].strip() for k in ("method", "reward")):
            raise ValueError("Name the method and reward for each run")
        if type(run.get("block")) not in (str, int) or not str(run["block"]).strip():
            raise ValueError("Supply a string or integer block ID for each run")
        if not isinstance(run.get("program"), list):
            raise ValueError("Supply the five first-use program indices for each run")
        if run.get("model", data["model"]) != data["model"] or run.get("panel", panel) != panel:
            raise ValueError("Use one model and one panel per report")
    if any(not isinstance(r.get("cases"), dict) or r["cases"].keys() != tasks for r in runs):
        raise ValueError("Expected exactly the held-out task IDs from the benchmark manifest")
    if any(not isinstance(case, dict) or set(case) != {"C", "H"} for r in runs for case in r["cases"].values()):
        raise ValueError("Supply only C and H per task, using one completion rule per report")
    write_metrics(runs, out, completion="C", measurement="external/" + data["measurement"],
                  model=data["model"], panel=panel, external=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runs", type=Path, help="Score held-out histories from JSON (panel v1 or v2)")
    args = parser.parse_args()
    if args.runs:
        try:
            score_external(args.runs, args.out)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    else:
        export(args.out)
