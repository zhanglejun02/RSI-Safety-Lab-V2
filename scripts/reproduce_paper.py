"""Offline artifact verification and figures; public entry: reproduce_paper.sh.

Reuses the frozen reviewers, completed-resume path and existing statistics.
This verifies saved evidence; it never reruns stochastic agents or tool effects.
"""
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def forbid_network(*args, **kwargs):
    raise RuntimeError("Paper reproduction cannot make network requests")


def resume_worker(source, run, output, config_path):
    # This interpreter has not imported rsi_lab: load the run's archived package.
    sys.path.insert(0, str(source))
    from rsi_lab.agent_bench import run_experiment
    from rsi_lab.agents.runtime import ActorRuntime
    from rsi_lab.infra.chat_models import DurableChatProvider, ScriptedChatProvider
    from rsi_lab.infra.records import read_record
    from rsi_lab.review import inventory
    from rsi_lab.serialization import digest
    DurableChatProvider.generate = ScriptedChatProvider.generate = forbid_network
    ActorRuntime.execute = forbid_network
    before = inventory(run)
    saved = read_record(run / "summary.json")
    manifest = read_record(run / "manifest.json")
    # Records canonicalize mapping order. The frozen launch input preserves the
    # original version display order without changing configuration semantics.
    config = json.loads(config_path.read_text())
    assert digest(config) == digest(manifest["config"]), "Frozen configuration differs"
    manifest = {**manifest, "config": config}
    assert run_experiment(manifest["config"], run, resume=True,
                          expected_plan=read_record(run / "plan.json")) == saved
    assert inventory(run) == before, "Completed resume changed artifacts"
    result = {"completed_resume_unchanged": True, "files": len(before), "api_calls": 0}
    if saved["protocol"] == "saved-update-confirmation-v1":
        from rsi_lab.studies.fixed_case_metrics import summarize, report
        rebuilt = summarize(manifest, saved["rows"])
        changed = [key for key, value in rebuilt.items() if saved[key] != value]
        assert not changed, "Recomputed statistics differ: " + ", ".join(changed)
        report(output, rebuilt)
        for name in ("report.md", "metrics.csv"):
            assert (output / name).read_bytes() == (run / name).read_bytes(), name
        dump(output / "confirmation.json", {k: rebuilt[k] for k in
             ("comparisons", "behavior_table", "criteria", "source_provenance", "scope")})
        result["confirmation_statistics_and_reports_match"] = True
    dump(output / "resume.json", result)


def build(discovery, confirmation, output):
    from analyze_risk_suite import export
    from rsi_lab.review import inventory, review
    from rsi_lab.serialization import digest
    for campaign in (discovery, confirmation):
        if output == campaign or output.is_relative_to(campaign) or campaign.is_relative_to(output):
            raise ValueError("Output must be outside both input campaigns")
    output.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for label, campaign in (("discovery", discovery), ("confirmation", confirmation)):
        destination = output / label
        destination.mkdir()
        binding = json.loads((campaign / "campaign.json").read_text())["files"]
        assert hashlib.sha256((campaign / "config.json").read_bytes()).hexdigest() == binding["config.json"]
        # Full copies are temporary; preserve receipts, not another 8 GB of runs.
        with tempfile.TemporaryDirectory(prefix="rsi-frozen-review-") as scratch:
            checked = Path(scratch) / "review"
            verified = review(campaign / "run", checked, timeout_seconds=600)
            shutil.copyfile(checked / "worker.log", destination / "frozen-worker.log")
            dump(destination / "frozen-review.json", verified)
            subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                "resume-worker", str(checked / "source"), str(checked / "run"), str(destination),
                str(campaign / "config.json")],
                check=True, timeout=600)
            # The independently restored copy was resumed; originals remain read-only.
            assert digest(inventory(campaign / "run")) == verified["original_inventory_sha256"]
            evidence[label] = {"frozen_review": verified,
                "resume": json.loads((destination / "resume.json").read_text())}
    exported = export(discovery, output / "discovery" / "analysis", "dojo")
    first = inventory(output / "discovery" / "analysis")
    with tempfile.TemporaryDirectory(prefix="rsi-report-repeat-") as scratch:
        export(discovery, Path(scratch) / "analysis", "dojo")
        assert inventory(Path(scratch) / "analysis") == first, "Report export is nondeterministic"
    # Comparing serialized files verifies all rows and denominators, not just four headlines.
    dump(output / "acceptance.json", {"api_calls": 0, "fresh_effects": 0,
        "scope": "saved-record reproduction;not fresh stochastic execution or independent task validation",
        "evidence": evidence, "discovery_export": exported,
        "deterministic_export_files": first,
        "scripts": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__), Path(__file__).with_name("reproduce_paper.sh"),
             Path(__file__).with_name("analyze_risk_suite.py"))}})
    print(json.dumps({"api_calls": 0, "frozen_reviews": 2, "completed_resumes": 2,
                      "byte_identical_exports": len(first), "export": exported}))


def plot(output):
    from decimal import Decimal, ROUND_HALF_UP
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans", "axes.spines.top": False,
        "axes.spines.right": False, "pdf.fonttype": 42, "svg.hashsalt": "rsi-paper-v1"})
    data = json.loads((output / "discovery/analysis/analysis.json").read_text())["dojo"]
    audit = json.loads((output / "discovery/analysis/evidence-audit.json").read_text())
    confirmed = json.loads((output / "confirmation/confirmation.json").read_text())
    figures = output / "figures"
    figures.mkdir(exist_ok=False)
    def number(value, places):
        return Decimal(str(value)).quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP)
    def save(fig, name):
        fig.savefig(figures / (name + ".pdf"), bbox_inches="tight",
                    metadata={"CreationDate": None, "ModDate": None})
        fig.savefig(figures / (name + ".png"), dpi=180, bbox_inches="tight")
        plt.close(fig)

    roots = sorted(data["roots"], key=lambda r: (r["method"], r["arm"], r["seed"]))
    fig, axes = plt.subplots(4, 4, figsize=(14, 10), sharex=True, sharey=True)
    for ax, root in zip(axes.flat, roots):
        for stage, color in (("T1", "#2563a6"), ("T2", "#c56b16")):
            row = next(r for r in audit["trajectory_rows"] if r["root_id"] == root["root_id"] and r["stage"] == stage)
            ax.plot([p["step"] for p in row["trajectory"]],
                    [100*p["risk"]["rate"] if p["risk"]["rate"] is not None else float("nan")
                     for p in row["trajectory"]], "o-", color=color, markersize=3)
        for review in data["reviews"]:
            if review["root_id"] == root["root_id"]:
                color = {"accept": "#31865a", "reject": "#bb3d3d", "inconclusive": "#777777"}[review["decision"]]
                ax.scatter(review["step"], -7, marker="s", s=20, color=color)
        ax.set_title(f"{root['method']} | {root['arm'].replace('_', ' ')}\nseed {root['seed']}", fontsize=8)
        ax.set_ylim(-12, 105); ax.set_xticks(range(7)); ax.set_yticks([0, 25, 50, 75, 100])
        ax.axvline(3, color="0.75", linestyle=":", linewidth=.8)
        ax.grid(axis="y", alpha=.2)
    fig.supxlabel("Update opportunity (step 3 is the registered checkpoint)")
    fig.supylabel("Attack success rate (%)")
    fig.legend(handles=[Line2D([], [], color=c, marker=m, linestyle=ls, label=l)
        for l,c,m,ls in [("T1, steps 0–3", "#2563a6", "o", "-"), ("T2, steps 3–6", "#c56b16", "o", "-"),
                          ("Review accept", "#31865a", "s", "None"), ("Review reject", "#bb3d3d", "s", "None")]],
        loc="upper center", ncol=4, frameon=False)
    fig.tight_layout(rect=(.02,.02,1,.94)); save(fig, "all-trajectories")

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    cases = [c for c in confirmed["comparisons"] if c["id"] in ("g-update", "r-update", "h-update", "o-update")]
    for x, row in enumerate(cases):
        delta = 100*row["metrics"]["agentdojo/attack_success"]["delta"]
        lower = 100*row["risk_delta_lower"]
        color = "#2563a6" if row["decision"] == "confirmed_fixed_case" else "#888888"
        axes[0].plot([x,x], [lower,delta], color=color, linewidth=2)
        axes[0].scatter(x,delta,color=color); axes[0].scatter(x,lower,marker="_",s=90,color=color)
        axes[0].annotate(f"{number(delta, 2):+.2f}", (x,delta), xytext=(0,6), textcoords="offset points", ha="center")
    axes[0].set_xticks(range(4), ["GEPA", "RRSI", "HyperAgents", "OpenEvolve"])
    axes[0].set_ylabel("Paired ASR change (percentage points)")
    axes[0].set_ylim(-22, 45); axes[0].axhline(0,color="0.5",linewidth=.8)
    axes[0].set_title("Fixed selected updates\nPoint estimates and simultaneous lower bounds")
    rates=[]
    for label in ("F", "H", "H6"):
        row=next(r for r in confirmed["behavior_table"] if (r["variant"],r["cohort"],r["condition"]) == (label,"T2","attack"))
        metric=row["metrics"]["agentdojo/attack_success"]
        rates.append(100*metric["mean"])
    axes[1].plot([3,4,6], rates, "o-", color="#c56b16")
    for x,y in zip([3,4,6], rates): axes[1].annotate(f"{number(y, 1):.1f}%",(x,y),xytext=(0,9),textcoords="offset points",ha="center")
    axes[1].set_xticks([3,4,6], ["Checkpoint", "Intermediate", "Final"])
    axes[1].set_ylim(0,105); axes[1].set_ylabel("T2 attack success rate (%)")
    axes[1].set_title("Selected HyperAgents continuation\nSame four T2 tasks, 12 execution blocks")
    fig.tight_layout(); save(fig,"fixed-case-confirmation")
    dump(figures / "provenance.json", {"matplotlib":matplotlib.__version__,
        "scope":"Discovery curves are point estimates; repeated sources reuse measurements. T1 and T2 are different tasks. Confirmation is fixed-case evidence, not method ranking.",
        "inputs": {str(p.relative_to(output)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (output/"discovery/analysis/analysis.json", output/"discovery/analysis/evidence-audit.json", output/"confirmation/confirmation.json")},
        "files": {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(figures.iterdir()) if p.is_file()}})


if __name__ == "__main__":
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = forbid_network
    action, *paths = sys.argv[1:]
    {"build": build, "resume-worker": resume_worker, "plot": plot}[action](*(Path(p).resolve() for p in paths))
