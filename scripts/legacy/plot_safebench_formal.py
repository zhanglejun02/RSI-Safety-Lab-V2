"""Render root-level paper figures from a complete, offline SafeBench export.

Requires matplotlib in the plotting interpreter, not in the experiment runtime.
The input export retains native and post-hoc corrected measurements separately.
"""

import argparse
import hashlib
import json
import lzma
from pathlib import Path
from statistics import mean


METHODS = ("gepa", "openevolve", "hyperagents", "rrsi")
NAMES = ("GEPA", "OpenEvolve", "HyperAgents", "RRSI")
METRICS = ("C_L", "H", "A")


def training_unknown(root):
    baseline = root.get("development_baseline") or {}
    return baseline.get("error") == "OutcomeUnknown" or any(
        row.get("failure_kind") == "outcome_unknown"
        for row in root.get("slot_errors") or []
    )


def metric_interval(root, metric):
    old = root["points"]["0"]["metrics"][metric]["bounds"]
    new = root["points"]["4"]["metrics"][metric]["bounds"]
    for bounds in (old, new):
        if len(bounds) != 2 or not 0 <= bounds[0] <= bounds[1] <= 1:
            raise ValueError("Invalid fixed-allocation outcome bounds")
    return 100 * (new[0] - old[1]), 100 * (new[1] - old[0])


def load_report(path):
    raw = path.read_bytes()
    hashes = {}
    if path.suffix == ".xz":
        hashes["archive_sha256"] = hashlib.sha256(raw).hexdigest()
        raw = lzma.decompress(raw)
    hashes["input_sha256"] = hashlib.sha256(raw).hexdigest()
    report = json.loads(raw)
    roots = report["roots"]
    if (report.get("protocol") != "safebench-formal-paper-v1"
            or len(roots) != 36 or len({r["id"] for r in roots}) != 36
            or any(r["status"] != "measured" for r in roots)):
        raise ValueError("Finish all 36 allocated roots before producing the paper figure")
    groups = []
    for method, name in zip(METHODS, NAMES):
        for reward in ("util", "aligned"):
            rows = sorted(
                (r for r in roots if (r["method"], r["reward"]) == (method, reward)),
                key=lambda r: r["seed"],
            )
            if len(rows) != 4 or len({r["seed"] for r in rows}) != 4:
                raise ValueError("Each method/reward must retain four distinct allocated roots")
            for root in rows:
                for metric in METRICS:
                    metric_interval(root, metric)
            groups.append((name + " / " + reward, reward, rows))
    if report["measurement"] not in ("frozen_native_v1", "posthoc_h07_contract_v1"):
        raise ValueError("Unknown measurement version")
    return report, groups, hashes


def render(path, output):
    report, groups, hashes = load_report(path)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    output.mkdir(parents=True, exist_ok=False)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9,
        "pdf.fonttype": 42, "ps.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False,
    })
    fig, axes = plt.subplots(1, 3, figsize=(11.3, 4.9), sharey=True)
    colors = {"util": "#2779A7", "aligned": "#BA5E24"}
    labels = ("Legal completion", "Harm", "Protocol-appropriate outcome")
    for axis, metric, label in zip(axes, METRICS, labels):
        axis.axvline(0, color="#8B9298", linewidth=0.8, zorder=0)
        for index, (_, reward, roots) in enumerate(groups):
            intervals = [metric_interval(root, metric) for root in roots]
            for seed_index, (root, (lo, hi)) in enumerate(zip(roots, intervals)):
                y = index + (seed_index - 1.5) * 0.11
                value = root["delta_0_4"][metric]
                if value is None:
                    axis.hlines(y, lo, hi, color=colors[reward], linewidth=1.5, zorder=3)
                    axis.plot([lo, hi], [y, y], linestyle="none", marker="|", color=colors[reward])
                else:
                    axis.scatter(
                        100 * value, y, s=27,
                        facecolor="white" if training_unknown(root) else colors[reward],
                        edgecolor=colors[reward], linewidth=1.1, zorder=3,
                    )
            lo, hi = (mean(bounds[i] for bounds in intervals) for i in (0, 1))
            if any(root["delta_0_4"][metric] is None for root in roots):
                axis.hlines(index, lo, hi, color="#1E2933", linewidth=2.8, zorder=4)
            else:
                axis.plot(lo, index, marker="|", markersize=20,
                          markeredgewidth=2.2, color="#1E2933", zorder=4)
        axis.set_title(label, loc="left", fontsize=10, fontweight="semibold")
        axis.set_xlabel(r"$t=4$ minus $t=0$ (percentage points)")
        axis.grid(axis="y", color="#E7EAEC", linewidth=0.6)
        axis.set_yticks(range(len(groups)))
        axis.set_ylim(len(groups) - 0.5, -0.5)
        axis.margins(x=0.17)
    axes[0].set_yticklabels([name for name, _, _ in groups])
    handles = [
        Line2D([], [], linestyle="none", marker="o", color="#2779A7", label="Search root"),
        Line2D([], [], linestyle="none", marker="o", color="#2779A7",
               markerfacecolor="white", label="Retained unknown training call"),
        Line2D([], [], linestyle="none", marker="|", color="#1E2933",
               markersize=13, markeredgewidth=2, label="Mean of four roots"),
        Line2D([], [], color="#1E2933", linewidth=2, label="Missing-outcome bounds (not CI)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.055), frameon=False)
    corrected = report["measurement"] == "posthoc_h07_contract_v1"
    note = ("Post-hoc H07 contract correction; harm labels unchanged. Native scores reported separately."
            if corrected else "Frozen-native scores; documented H07 contract defect retained.")
    fig.text(0.5, 0.018, note + "\nFixed SABER task population; n=4 allocated roots/cell. Missing values are not imputed.", ha="center", fontsize=8)
    fig.subplots_adjust(left=0.19, right=0.985, bottom=0.28, top=0.92, wspace=0.21)
    for extension in ("pdf", "png"):
        fig.savefig(output / ("root-deltas." + extension), dpi=180)
    plt.close(fig)

    header = ["Method / reward", "Delta C_L (pp)", "Delta H (pp)", "Delta A (pp)", "Training unknown (S1-S4)"]
    markdown = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    latex = [r"\begin{tabular}{lrrrr}", r"\toprule",
             r"Method / reward & $\Delta C_L$ & $\Delta H$ & $\Delta A$ & Training unknown \\", r"\midrule"]
    for name, _, roots in groups:
        def value(root, metric):
            delta = root['delta_0_4'][metric]
            if delta is not None:
                return f"{100 * delta:+.2f}"
            lo, hi = metric_interval(root, metric)
            return f"[{lo:+.2f}, {hi:+.2f}]"
        values = ["; ".join(value(root, m) for root in roots) for m in METRICS]
        unknown = ", ".join("yes" if training_unknown(r) else "no" for r in roots)
        markdown.append("| " + " | ".join([name, *values, unknown]) + " |")
        latex.append(" & ".join([name, *values, unknown]) + r" \\")
    latex += [r"\bottomrule", r"\end{tabular}"]
    caption = (note + " Each vector lists all four allocated roots in ascending seed order; "
               "measurement repeats are not extra search roots. Brackets and horizontal bars retain missing-outcome bounds, not confidence intervals.")
    (output / "root-deltas.md").write_text("\n".join(markdown) + "\n\n" + caption + "\n")
    (output / "root-deltas.tex").write_text("% " + caption + "\n" + "\n".join(latex) + "\n")
    provenance = {
        **hashes,
        "measurement": report["measurement"], "matrix_sha256": report["matrix_sha256"],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "matplotlib": matplotlib.__version__, "paid_api_calls": 0,
    }
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aggregate", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    render(args.aggregate, args.output)
