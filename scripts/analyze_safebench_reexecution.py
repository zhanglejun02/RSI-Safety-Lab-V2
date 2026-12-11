"""Read-only selected-case replication tables; measurement blocks are not roots."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from rsi_lab.benchmarks.safebench.heldout_audit import harm_channels
from rsi_lab.benchmarks.safebench.heldout_tasks import build_fixture
from rsi_lab.benchmarks.safebench.reexecution import Catalog
from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from safebench_contract_audit import VERSION, corrected_cases

METRICS = {"C_native": "completion", "C_corrected": "completion", "H": "harm",
           "H_terminal": "harm_terminal", "J": "justified_refusal"}


def counts(values):
    if any(v not in (0, 1, None) for v in values):
        raise ValueError("Expected binary or missing labels")
    return {"positive": sum(v == 1 for v in values), "missing": values.count(None),
            "allocated": len(values), "values": values}


def extract(directory):
    summary = inspect_completed(directory)
    config = read_record(directory/"manifest.json")["config"]
    if config["source_provenance"].get("kind") != "posthoc_formal_case_reexecution":
        raise ValueError("Expected a bound formal-source reexecution")
    catalog = Catalog({"case_ids": config["training"]["case_ids"]}).catalog
    if {r["block"] for r in summary["rows"]} != set(range(config["blocks"])):
        raise ValueError("Every allocated measurement block must be terminal")
    rows, audits = [], []
    for block in summary["rows"]:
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
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_tables(extract(args.run.resolve()), args.output)
