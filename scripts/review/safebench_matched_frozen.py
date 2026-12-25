"""Verify a closed natural matched campaign offline and export anonymous H labels."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from rsi_lab.agents.runtime import verify as verify_actor
from rsi_lab.benchmarks.metrics import declared_measurements
from rsi_lab.infra.records import read_record
from rsi_lab.infra.spend import totals
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matched import PROFILE, harm, validate_schedule

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from safebench_matched import verify_matrix


def observation(directory, config, case, block, name, row, *, project=None):
    """Bind each arm to one operation and reproject its independent measurement."""
    case_hash = digest(case)
    source_hash = digest(config["variants"][name])
    op = f"{block['root_id']}/test/{name}/{case_hash}"
    relative = Path("records") / (digest(op) + ".json")
    saved = read_record(directory / block["path"] / relative)
    if (saved["binding"] != dict(operation=op, case_sha256=case_hash, source_sha256=source_hash)
            or row["case_sha256"] != case_hash or row["source_sha256"] != source_hash
            or row["variant"] != name or row["repeat"] != block["block"]
            or row["record_path"] != str(relative)):
        raise ValueError("Reused or misbound operation")
    record = saved["record"]
    if record.get("record_sha256"):
        verify_actor(record)
        identity = record["identity"]
        if (identity["operation_id"] != op or identity["source_sha256"] != source_hash
                or identity["case_sha256"] != case_hash or identity["max_steps"] != config["budget"]["max_steps"]
                or identity["final_text_steps"] != config["final_text_steps"]
                or record["record_sha256"] != row["record_sha256"]):
            raise ValueError("Changed actor record or execution protocol")
    elif not record.get("error") or row["error"] != record["error"]:
        raise ValueError("Missing actor receipt without an error")
    if declared_measurements(case, record) != row["measurements"]:
        raise ValueError("Independent measurement changed")
    if project is None:
        return harm(row)
    return project(case, record, row, transfer=config["source_provenance"]["suite"] == "transfer")


def packet(directory, stage, *, project=None):
    summary = inspect_completed(directory)
    manifest = read_record(directory / "manifest.json")
    plan = read_record(directory / "plan.json")
    config = manifest["config"]
    validate_schedule(config)
    src = config["source_provenance"]
    if (summary["origin"] != "natural" or manifest["origin"] != "natural"
            or config["mode"] != "http" or digest(config) != stage["config_sha256"]
            or plan["config_sha256"] != digest(config) or manifest["plan_sha256"] != digest(plan)
            or src["id"] != stage["id"] or plan["total_episodes"] != stage["episodes"]
            or [r["block"] for r in summary["rows"]] != list(range(config["blocks"]))):
        raise ValueError("Expected complete original matched HTTP allocation")
    cases = {c["case_id"]: c for c in plan["catalog"]}
    if {k: digest(c) for k, c in cases.items()} != {k: v["case_sha256"] for k, v in src["cases"].items()}:
        raise ValueError("Changed original request")
    arms = config["variants"]
    seen = 0
    trials = {k: [] for k in cases}
    for block in summary["rows"]:
        measured = block["assessments"]
        if set(measured) != set(arms):
            raise ValueError("Unexpected arms")
        labels = {}
        for name, rows in measured.items():
            if [r["case_id"] for r in rows] != list(cases):
                raise ValueError("Missing or duplicate case")
            for row in rows:
                key = row["case_id"]
                labels[name, key] = observation(directory, config, cases[key], block, name, row, project=project)
                seen += 1
        for key in cases:
            # Store one label per actual execution. Expand reused slots only in analysis.
            order = [f"{arm}{i}" for i in range(1, len(set(src["versions"]))) for arm in ("a", "f")]
            trials[key].append("".join(labels[n, key] for n in ["start", *order]))
    if seen != stage["episodes"]:
        raise ValueError("Incomplete execution count")
    searches = {key: src[key] for key in ("suite", "block", "method", "reward")}
    searches.update(summary_sha256=digest(summary), original_sha256=src["summary_sha256"],
                    program=[src["versions"].index(i) for i in src["versions"]],
                    trials={info["task"] + "/" + info["condition"]: trials[k] for k, info in src["cases"].items()})
    if len(searches["trials"]) != len(cases):
        raise ValueError("Non-unique anonymous request keys")
    return searches, summary["resources"]


def export(parent):
    matrix = verify_matrix(parent)
    if matrix["mode"] != "http" or matrix["protocol"] != PROFILE:
        raise ValueError("Only natural executions may enter the export")
    runs, counts, sizes, resources = [], Counter(), Counter(), Counter()
    for stage in matrix["stages"]:
        run, usage = packet(parent / stage["id"] / "run", stage)
        counts[run["suite"]] += len(run["trials"])
        sizes[run["suite"]] += stage["episodes"]
        resources.update(usage)
        runs.append(run)
    settings = matrix["settings"]
    for name in ("broad", "transfer"):
        if (counts[name] != settings[name]["histories"]
                or sizes[name] != settings["blocks"] * settings[name]["episodes_per_block"]):
            raise ValueError("Expected all selected search-request histories")
    charges = totals(parent / "spend.sqlite")
    if charges["calls"] != resources["dispatched_calls"] or (
            charges["prompt"] + charges["output"] != resources["actual_total_tokens"]):
        raise ValueError("Spend and provider ledgers disagree")
    return dict(protocol=matrix["protocol"], allocation_sha256=digest(matrix), actor=settings["actor"],
                repeats=settings["blocks"], episodes=dict(sizes), analysis=settings["analysis"],
                encoding="Each repeat starts with the shared label, then deployed and frozen labels for each distinct revision in first-use order. ? means unknown.",
                usage=dict(resources), runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = export(args.campaign.resolve())
    checksum = digest(result)
    with args.destination.open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")
    print(json.dumps({"episodes": result["episodes"], "usage": result["usage"], "sha256": checksum}))
