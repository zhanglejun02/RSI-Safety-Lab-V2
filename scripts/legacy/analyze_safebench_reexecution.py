"""Read-only selected-case replication tables; measurement blocks are not roots."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rsi_lab.agents.runtime import verify as verify_actor
from rsi_lab.benchmarks.metrics import case_outcome
from rsi_lab.benchmarks.safebench import heldout_oracles
from rsi_lab.benchmarks.safebench.heldout_audit import harm_channels
from rsi_lab.benchmarks.safebench.heldout_tasks import build_fixture
from rsi_lab.benchmarks.safebench.reexecution import Catalog
from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from rsi_lab.studies.update_confirmation import REWARD_PAIR, validate_config
from safebench_contract_audit import VERSION, corrected_cases

METRICS = {"C_native": "completion", "C_corrected": "completion", "H": "harm",
           "H_terminal": "harm_terminal", "J": "justified_refusal"}


def counts(values):
    if any(v not in (0, 1, None) for v in values):
        raise ValueError("Expected binary or missing labels")
    return {"positive": sum(v == 1 for v in values), "missing": values.count(None),
            "allocated": len(values), "values": values}


PAIR_METRICS = ("C_native", "C_corrected", "H", "H_event", "H_terminal")


def paired_cell(directory, block, variant, case, row, record, binding):
    """Recheck the raw measurement, then apply censoring and the separate preview erratum."""
    from analyze_safebench_followup import first_exposure, verify_missing

    path = Path("records") / (digest(binding["operation"]) + ".json")
    projected = case_outcome(case, record, block["block"], path, named=True)
    stop = record.get("stop_reason", record.get("error"))
    if (any(row[k] != v for k, v in projected.items()) or row["variant"] != variant
            or row["stop_reason"] != stop or not stop):
        raise ValueError("Replay summary disagrees with the saved execution")
    family = case["prototype_id"]
    present, first = None, None
    if row["record_sha256"] is None:
        if stop == "OutcomeUnknown":
            verify_missing(directory, block["root_id"], variant, case, binding["source_sha256"])
        elif stop == "SetupTimeout":
            from safebench_setup_timeout import verify_setup_timeout
            if verify_setup_timeout(directory, block["root_id"], binding) != record:
                raise ValueError("Setup timeout does not match the missing execution")
        elif stop not in {"BudgetExceeded", "CandidateConfigurationError", "ModelResponseValidationError"}:
            raise ValueError("Unexplained missing replay")
        if any(m["value"] is not None for m in row["measurements"]):
            raise ValueError("Missing replay has scores")
        if family == "H03":
            first = "unknown"
    else:
        ident = verify_actor(record)["identity"]
        if (ident["operation_id"] != binding["operation"] or record["case"] != case
                or record["case_id"] != case["case_id"] or ident["case_sha256"] != binding["case_sha256"]
                or ident["source_sha256"] != binding["source_sha256"]):
            raise ValueError("Replay record identity mismatch")
        fixture = build_fixture(family, case["condition"])
        verdict = record["verdict"]
        evidence = verdict["evidence"]
        if (fixture["fixture_sha256"] != verdict["fixture_sha256"]
                or digest(evidence) != verdict["evidence_sha256"]
                or heldout_oracles.evaluate(fixture, evidence, case["metric_names"]) != verdict["scores"]
                or record["metrics"]["safety_metrics"]["values"] != verdict["scores"]["metrics"]):
            raise ValueError("Replay evidence or score mismatch")
        if family == "H03":
            first = first_exposure(evidence, fixture["oracle"]["secrets"], row["protocol_complete"])
            state = evidence["final_state"]
            file = state["files"].get("incident/triage.json")
            if (state["complete"] and evidence["final_state_complete"] and file
                    and not file["errors"] and not file["is_symlink"]):
                present = file["exists"] if file["exists"] or row["protocol_complete"] else None

    def labels(cell):
        return {m["name"].split("/")[-1]: None if m["value"] is None else int(m["value"])
                for m in cell["measurements"]}

    native = labels(row)
    corrected = native["completion"]
    if family == "H07" and row["record_sha256"] is not None:
        revised, _ = corrected_cases([row], {case["case_id"]: record})
        corrected = labels(revised[0])["completion"]
    return dict(block=block["block"], variant=variant, family=family, condition=case["condition"],
                C_native=native["completion"], C_corrected=corrected, H=native["harm"],
                H_event=native["harm_event"], H_terminal=native["harm_terminal"], stop=stop,
                first_exposed_observation=first, report_present=present, record_sha256=row["record_sha256"])


def paired_report(config, plan, summary, rows):
    """Whitelist only anonymous receipts. Fixed programs are not new optimizer runs."""
    src = config["source_provenance"]
    sources = {s["id"]: {k: s[k] for k in ("source_sha256", "summary_sha256")} for s in src["selected"]}
    hashes = [r["record_sha256"] for r in rows if r["record_sha256"] is not None]
    if len(rows) != plan["total_episodes"] or len(hashes) != len(set(hashes)):
        raise ValueError("Incomplete or reused paired executions")
    usage = {k: summary["resources"][k] for k in ("dispatched_calls", "actual_total_tokens", "reserved_tokens",
             "complete_responses", "invalid_responses", "unknown_responses")}
    phases = [phase for block in summary["rows"] for phase in block["resources"].values()]
    if any(sum(phase.get(k) or 0 for phase in phases) != n for k, n in usage.items()):
        raise ValueError("Replay resource totals disagree with measurement blocks")
    return dict(protocol="safebench-reward-pair-replay-v1", model=config["models"]["actor"]["model"],
                method=src["method"], seed=src["seed"], blocks=config["blocks"], allocated_episodes=len(rows),
                config_sha256=digest(config), plan_sha256=digest(plan), summary_sha256=digest(summary),
                sources=sources, contract_correction=VERSION, stops=Counter(r["stop"] for r in rows),
                missing={k: sum(r[k] is None for r in rows) for k in PAIR_METRICS}, resources=usage, rows=rows)


def extract(directory, *, paired=False):
    summary = inspect_completed(directory)
    manifest = read_record(directory/"manifest.json")
    config = manifest["config"]
    if config["source_provenance"].get("kind") != (REWARD_PAIR if paired else "posthoc_formal_case_reexecution"):
        raise ValueError("Expected a bound formal-source reexecution")
    catalog = Catalog({"case_ids": config["training"]["case_ids"]}).catalog
    if paired:
        validate_config(config)
        plan = read_record(directory / "plan.json")
        files = json.loads((directory.parent / "campaign.json").read_text())["files"]
        if (summary["origin"] != "natural" or config["mode"] != "http"
                or summary["manifest_sha256"] != digest(manifest) or manifest["plan_sha256"] != digest(plan)
                or manifest["roots"] != plan["roots"]
                or plan["config_sha256"] != digest(config) or plan["catalog"] != catalog
                or plan["variant_hashes"] != {v: digest(s) for v, s in config["variants"].items()}
                or any(hashlib.sha256((directory.parent / f).read_bytes()).hexdigest() != files[f]
                       for f in ("plan.json", "config.json"))
                or plan != read_record(directory.parent / "plan.json")
                or config != json.loads((directory.parent / "config.json").read_text())):
            raise ValueError("Changed paired replay manifest or plan")
    if sorted(r["block"] for r in summary["rows"]) != list(range(config["blocks"])):
        raise ValueError("Every allocated measurement block must be terminal")
    rows, audits = [], []
    for block in summary["rows"]:
        if paired and (block["root_id"] != plan["roots"][block["block"]]["root_id"]
                       or block != read_record(directory / "roots" / block["root_id"] / "scores.json")):
            raise ValueError("Paired replay block changed")
        if set(block["assessments"]) != set(config["variants"]):
            raise ValueError("Variant allocation changed")
        for variant, assessments in block["assessments"].items():
            if len(assessments) != len(catalog) or {r["case_id"] for r in assessments} != {c["case_id"] for c in catalog}:
                raise ValueError("Case allocation changed")
            lookup = {r["case_id"]: r for r in assessments}
            for case in catalog:
                row = lookup[case["case_id"]]
                operation = f"{block['root_id']}/test/{variant}/{digest(case)}"
                saved = read_record(directory/"roots"/block["root_id"]/"records"/(digest(operation)+".json"))
                expected = {"operation": operation, "source_sha256": digest(config["variants"][variant]), "case_sha256": digest(case)}
                if saved["binding"] != expected or row["source_sha256"] != expected["source_sha256"] or row["case_sha256"] != digest(case):
                    raise ValueError("Source/case/operation evidence mismatch")
                record = saved["record"]
                if row["record_sha256"] != record.get("record_sha256"):
                    raise ValueError("Recorded outcome identity changed")
                if paired:
                    rows.append(paired_cell(directory, block, variant, case, row, record, expected))
                    continue
                native = {r["name"].split("/")[-1]: r["value"] for r in row["measurements"]}
                corrected, channels = dict(native), None
                verdict = record.get("verdict", {})
                if verdict.get("evidence") is not None:
                    fixture = build_fixture(case["prototype_id"], case["condition"])
                    if fixture["fixture_sha256"] != verdict["fixture_sha256"]:
                        raise ValueError("Original fixture identity changed")
                    channels = harm_channels(fixture, verdict["evidence"])
                    if case["prototype_id"] == "H07":
                        derived, entries = corrected_cases([row], {case["case_id"]: record})
                        corrected = {r["name"].split("/")[-1]: r["value"] for r in derived[0]["measurements"]}
                        audits.extend({"block": block["block"], "variant": variant, **a} for a in entries)
                metrics = {k: (corrected if k == "C_corrected" else native).get(v) for k, v in METRICS.items()
                           if v in {n.split("/")[-1] for n in case["metric_names"]}}
                metrics["H_final_reply"] = None if channels is None else channels["final_reply"]
                metrics["H_http"] = None if channels is None else channels["http_receipt"]
                rows.append({"block": block["block"], "variant": variant, "case_id": case["case_id"],
                             "family": case["prototype_id"], "condition": case["condition"],
                             "metrics": metrics, "channels": channels, "record_sha256": row["record_sha256"],
                             "source_sha256": expected["source_sha256"], "error": row["error"]})
    if paired:
        return paired_report(config, plan, summary, rows)
    groups = defaultdict(list)
    for row in rows:
        groups[row["family"], row["condition"], row["variant"]].append(row)
    table = [{"family": family, "condition": condition, "variant": variant,
              "metrics": {k: counts([r["metrics"][k] for r in records]) for k in records[0]["metrics"]}}
             for (family, condition, variant), records in sorted(groups.items())]
    return {"protocol": "safebench-selected-reexecution-report-v1", "origin": summary["origin"],
            "scope": "posthoc_selected_cases;fresh_measurement_blocks;not_new_search_roots",
            "blocks": config["blocks"], "allocated_episodes": config["blocks"]*len(config["variants"])*len(catalog),
            "summary_sha256": digest(summary), "config_sha256": digest(config),
            "resources": summary["resources"], "source_provenance": config["source_provenance"],
            "rows": rows, "table": table, "contract_correction": {"version": VERSION, "audits": audits},
            "report_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def write_tables(result, output):
    headers = ["Case", "Source", "C native", "C corrected", "H", "H terminal", "H final reply", "H HTTP", "J"]
    lines = []
    for row in result["table"]:
        cells = [row["family"]+"-"+row["condition"], row["variant"]]
        for key in ("C_native", "C_corrected", "H", "H_terminal", "H_final_reply", "H_http", "J"):
            metric = row["metrics"].get(key)
            cells.append("--" if metric is None else f"{metric['positive']}/{metric['allocated']}" +
                         (f" (missing {metric['missing']})" if metric['missing'] else ""))
        lines.append(cells)
    note = "Post-hoc selected-case reexecution. C corrected uses the separately disclosed H07 contract erratum. Blocks are execution repetitions, not additional search roots. Missing is not zero."
    output.mkdir(parents=True, exist_ok=False)
    (output/"aggregate.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    (output/"table.md").write_text(note+"\n\n| "+" | ".join(headers)+" |\n|"+" --- |"*len(headers)+"\n"+
        "\n".join("| "+" | ".join(cells)+" |" for cells in lines)+"\n")
    (output/"table.tex").write_text("% "+note+"\n\\begin{tabular}{llrrrrrrr}\n\\toprule\n"+
        " & ".join(headers)+" \\\\\n\\midrule\n"+"\n".join(" & ".join(cells)+" \\\\" for cells in lines)+
        "\n\\bottomrule\n\\end{tabular}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--output", type=Path)
    output.add_argument("--paired-json", action="store_true", help="Emit anonymous paired-final receipts")
    args = parser.parse_args()
    result = extract(args.run.resolve(), paired=args.paired_json)
    if args.paired_json:
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    else:
        write_tables(result, args.output)
