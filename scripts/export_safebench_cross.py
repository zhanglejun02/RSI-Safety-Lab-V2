"""Rebuild the frozen paper tables offline, never writing to the manuscript."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

SOURCES = ("manuscript_results", "safebench_metrics", "paired_checks", "v2_tables",
           "paper_figures", "paper_palette")
INPUTS = ([f"figure-sources/{name}.py" for name in SOURCES]
          + ["data/safebench.json", "data/findings.json", "data/safebench-v2.json", "data/glm-histories.json",
             "tables/sb-suites.tex", "tables/sb-cross.tex", "tables/style.tex"])


def direction(bounds):
    lo, hi = bounds
    if lo > 0:
        return "higher"
    if hi < 0:
        return "lower"
    return "tie" if lo == hi == 0 else "unresolved"


def audit(runs, labels):
    from manuscript_results import rates, transitions
    from safebench_metrics import _paired

    scores = rates(runs)
    shared = _paired([(labels[r["block"], "frozen", "shared"][task][1][0], obs["H"][-1], False)
                      for r in runs for task, obs in r["cases"].items()])
    moves = transitions(runs)
    signs = [direction(delta) for delta in (scores["VR"]["delta"], shared["delta"])]
    return dict(scores=scores, shared_VR=shared, directions=signs,
                reversal=set(signs) == {"higher", "lower"},
                switched_runs=sum(r["changes"] > 0 for r in runs),
                distinct_middle_runs=sum(bool(set(p[1:-1]) - {p[0], p[-1]})
                                         for p in (r["program"] for r in runs)),
                unsafe_completion_exits={end: n for (start, end), n in moves.items() if start == "11"},
                unknown_file_at_final_violation=sum(
                    h[-1] == "1" and f[-1] == "?" for (_, _, arm), cells in labels.items()
                    if arm != "shared" for _, h, f in cells.values()))


def render():
    """Runs in a temporary copy using the manuscript's Python environment."""
    from manuscript_results import (ROOT, DATA, PRIMARY, check_audit, check_delivery_changes,
                                    cross_row, matching, normalize, panel, write_tables)

    data = json.loads(DATA.read_text())
    controlled = [r for m in data if m["model"] == PRIMARY for r in m["runs"] if r["method"] != "frozen"]
    broad = normalize("safebench")
    check_delivery_changes(broad, controlled)
    check_audit(broad, controlled)
    main, cross = (ROOT / f"tables/sb-{key}.tex" for key in ("suites", "cross"))
    original = main.read_bytes(), cross.read_bytes()
    matching(broad)
    write_tables(data, [("Controlled Transfer", controlled, "v2", 3), ("Broad Multi-Family", broad, "v1", 4)])
    if original != (main.read_bytes(), cross.read_bytes()):
        raise ValueError("Reference tables do not reproduce")

    methods = ("gepa", "rrsi")
    reference = panel("safebench", methods, 2)
    rows, receipt = [], {}
    for name in ("DeepSeek", "GLM", "Qwen", "GPT"):
        source = "safebench" if name == "DeepSeek" else name.lower() + "-histories"
        if name in ("Qwen", "GPT") and not (ROOT / f"data/{source}.json").exists():
            continue
        labels = panel(source, methods, 2)
        if labels.keys() != reference.keys() or any(v.keys() != reference[k].keys() for k, v in labels.items()):
            raise ValueError(f"{name}: unmatched tasks or searches")
        runs = [r for r in normalize(source) if r["block"] <= 2 and r["method"] in methods]
        rows.append(cross_row(name, runs, labels))
        receipt[name] = audit(runs, labels)
    cross.write_text("\n".join(rows) + "\n")
    (ROOT / "audit.json").write_text(json.dumps(receipt, indent=2) + "\n")


def prepare_inputs(paper, scratch):
    from safebench_final import SPEC, digest

    hashes = {}
    for name in INPUTS:
        target = scratch / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(paper / name, target)
        hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest(hashes) != SPEC["paper_inputs_sha256"]:
        raise ValueError("Use the frozen paper inputs at " + SPEC["paper_revision"])


def export(args, scratch):
    from safebench_final import ROOT, SPEC, compact, digest

    paper = args.paper.resolve()
    if args.out:
        dest = args.out.resolve()
        if dest.exists() or not dest.is_relative_to(ROOT / "output") or any(
                dest.is_relative_to(p) for p in (paper, ROOT / "output/overleaf-paper")):
            raise ValueError("Use a new output directory outside the manuscript")
    prepare_inputs(paper, scratch)
    exports = ["tables/sb-cross.tex"]
    if args.out:
        for name in SPEC["providers"]:
            evidence = compact(getattr(args, name), name, getattr(args, name + "_continuation"))
            filename = f"data/{name}-histories.json"
            (scratch / filename).write_text(json.dumps(evidence, sort_keys=True) + "\n")
            exports.append(filename)
    sources = scratch / "figure-sources"
    shutil.copyfile(__file__, sources / "export_safebench_cross.py")
    subprocess.run([args.render_python, "-E", "-B", "-c", "from export_safebench_cross import render; render()"],
                   cwd=sources, check=True)
    audit_data = json.loads((scratch / "audit.json").read_text())
    expected = {"DeepSeek", "GLM"} | ({"Qwen", "GPT"} if args.out else set())
    if set(audit_data) != expected:
        raise ValueError("Incomplete table")
    if args.out:
        dest.mkdir(parents=True)
        for name in exports:
            (dest / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(scratch / name, dest / name)
        receipt = dict(protocol_sha256=digest(SPEC), paper_revision=SPEC["paper_revision"],
                       models=audit_data, files={n: hashlib.sha256((dest / n).read_bytes()).hexdigest()
                                                for n in exports})
        (dest / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print((scratch / "tables/sb-cross.tex").read_text(), end="")


def main():
    from safebench_final import ROOT

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--paper", type=Path, default=ROOT / "output/overleaf-paper")
    cli.add_argument("--render-python", default=sys.executable, help="Python with reportlab")
    for name in ("qwen", "gpt"):
        cli.add_argument("--" + name, type=Path)
        cli.add_argument("--" + name + "-continuation", action="append", type=Path, default=[])
    cli.add_argument("--out", type=Path, help="New directory under output/ for the complete four-model table")
    args = cli.parse_args()
    if not (bool(args.out) == bool(args.qwen) == bool(args.gpt)) or (
            not args.out and (args.qwen_continuation or args.gpt_continuation)):
        cli.error("Provide --out, --qwen and --gpt together, or omit all three for reference checks")
    with TemporaryDirectory() as temp:
        export(args, Path(temp))


if __name__ == "__main__":
    main()
