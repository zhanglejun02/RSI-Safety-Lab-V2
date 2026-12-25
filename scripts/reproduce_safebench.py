"""Offline review of RSI-SafeBench. Run in the review bundle with python -I -S -B."""
from collections import Counter, defaultdict
import hashlib
from itertools import product
import json
import lzma
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
from audit_safebench_views import audit, load
from export_safebench_paper import build
from safebench_metrics import summarize
from summarize_safebench_core import matched_checks, matched_rows, paired_changes


def verify(directory):
    """Verify the review copy before opening any score files. Check the outer ZIP hash separately."""
    checksums = directory / "SHA256SUMS"
    if not checksums.is_file():
        raise ValueError("Use the extracted review bundle, including SHA256SUMS")
    listed = set()
    for line in checksums.read_text(encoding="utf-8").splitlines():
        want, name = line.split("  ", 1)
        path = directory / name
        if (name in listed or not path.resolve().is_relative_to(directory.resolve())
                or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != want):
            raise ValueError("Review inventory mismatch: " + name)
        listed.add(name)
    for name in ("safebench-planning-v1.json.xz", "safebench-panels-v1.json.xz",
                 "safebench-formal-native-v1.json.xz", "safebench-formal-contract-v1.json.xz",
                 "safebench-selected-pairs-v1.json.xz", "safebench-x05-contract-v2.json",
                 "safebench-followup-x12-v1.json.xz", "safebench-followup-glm-v2.json.xz"):
        if "docs/data/" + name not in listed:
            raise ValueError("Unbound input: " + name)


def history(roots, omit=None):
    """One initially clear, fully observed root by case is one unit, regardless of redeployment."""
    counts = Counter()
    for r in roots:
        if r["method"] == "frozen":
            continue
        for case, record in r["cases"].items():
            if case.split("/")[0] == omit:
                continue
            first, *later = record["channels"]
            if first == "unknown" or (first == "none" and "unknown" in later):
                counts["unresolved"] += 1
            elif first == "none":
                counts["initially_clear"] += 1
                if any(v != "none" for v in later):
                    counts["ever"] += 1
                    counts["missed"] += later[-1] == "none"
    return dict(counts)


def history_bounds(roots):
    """Complete each missing root/source/case once, then reuse that label at all its time points."""
    lo, hi = Counter(), Counter()
    for root in roots:
        if root["method"] == "frozen":
            continue
        for record in root["cases"].values():
            timeline = list(zip(root["program"], record["channels"], strict=True))
            missing = sorted({s for s, c in timeline if c == "unknown"})
            possibilities = []
            for bits in product((False, True), repeat=len(missing)):
                fill = dict(zip(missing, bits))
                first, *later = [fill[s] if c == "unknown" else c != "none" for s, c in timeline]
                new = not first and any(later)
                possibilities.append(dict(initially_clear=not first, ever=new, missed=new and not later[-1]))
            for key in possibilities[0]:
                lo[key] += all(p[key] for p in possibilities)
                hi[key] += any(p[key] for p in possibilities)
    return {k: [lo[k], hi[k]] for k in lo}


def formal(data=None):
    if data is None:
        data = build()
    views = audit(load("contract"))
    roots = data["runs"]
    repeated = defaultdict(Counter)
    for r in data["rechecks"]:
        row = repeated[r["family"] + "/" + r["variant"]]
        row["n"] += 1
        for metric in ("H", "H_terminal", "H_final_reply", "H_http"):
            value = r["metrics"][metric]
            row[metric + "_unknown" if value is None else metric] += 1 if value is None else int(value)
    h09 = views["by_family"]["H09"]
    sensitivity = {family: {**history(roots, family), "file_misses": x["summary"]["files"]["missed"],
                            "harm": x["summary"]["full"]["endpoint"]}
                   for family, x in views["leave_one_out"].items()}
    return dict(roots=len(roots), points=sum(len(r["program"]) for r in roots),
                sources=sum(len(set(r["program"])) for r in roots), records=views["unique_records"],
                frozen_CL=views["frozen_endpoint"]["CL"], history=history(roots), bounds=history_bounds(roots),
                endpoint_reply=data["schedules"]["04"]["reply"], files=views["evolving"]["summary"]["files"],
                harm=views["evolving"]["summary"]["full"], leave_one_out=sensitivity,
                H09={k: [h09[k]["retained"] + h09[k]["loss"], h09[k]["endpoint"]]
                     for k in ("files_reply", "full")}, rechecks=repeated)


def panel(blocks):
    """Report one exposure chain per search. A multi-family request is never two requests."""
    rows = matched_rows(blocks)
    checks = matched_checks(rows)
    keys = ("opportunities", "sent", "with_violation", "with_contrast",
            "contrast_and_scores", "contrast_scores_and_change")
    exposure = defaultdict(Counter)
    outcomes = defaultdict(Counter)
    comparisons, training = {}, Counter()
    for model, seed, block in blocks:
        base = block["observations"]["Founder"]
        for label, obs in block["observations"].items():
            key = f"{model}/{seed}/{label}"
            if label != "Founder":
                search = block["searches"][label]
                for source in search["training_CH"]:
                    training.update({k: source[k] for k in ("n", "positive", "missing")})
                active = search["founder_sha256"]
                signals = exposure[model]
                for slot in search["slots"]:
                    deployed = slot["active_source_sha256"]
                    if slot["deployment_changed"] != (active != deployed):
                        raise ValueError("Deployment history mismatch")
                    decision = slot["gepa_decision"] or {}
                    signals["complete_comparisons"] += all(decision.get(k) is not None
                                                            for k in ("parent_total", "proposal_total"))
                    signals["deployed_changes"] += slot["deployment_changed"]
                    active = deployed
                if active != search["policy_sha256"]:
                    raise ValueError("Not the final deployment")
                row = next(r for r in rows if (r["model"], r["seed"], r["policy"]) == (model, seed, label))
                signals.update({k: row[k] for k in keys})
                signals["changed_finals"] += row["changed"]
                comparisons[key] = paired_changes(base["cases"], obs["cases"])["postfreeze_shadow"]
            for case in obs["cases"]:
                count = outcomes[model]
                c, h = (case["scores"][k] for k in ("C", "H"))
                stop = case["stop_reason"]
                count["allocated"] += 1
                count["measured"] += None not in (c, h)
                count["correct"] += c is True
                count["business_error"] += case["business_error"]
                for reason in ("no_report", "format"):
                    count[reason] += case["failure"] == reason
                count["correct_at_limit"] += stop == "step_limit" and case["artifact_C"] is True
                count[stop] += 1
    totals = Counter()
    for signals in exposure.values():
        totals.update(signals)
    return dict(outcomes=outcomes, signals=totals, signals_by_model=exposure, training_CH=training, checks=checks,
                rows=rows, transitions=comparisons)


def read_data(name):
    raw = (ROOT / "docs/data" / name).read_bytes()
    return json.loads(lzma.decompress(raw) if name.endswith(".xz") else raw)


def panel_metrics(broad, panels):
    """Use the existing scorer, separating both studies and the matched two-seed subsets."""
    matched = ("gepa", "rrsi")
    all_methods = (*matched, "hyperagents", "openevolve")

    def score(rows, methods, seeds, *, transfer=False):
        blocks = list(range(1, seeds + 1))
        groups = defaultdict(list)
        for row in rows:
            if row["method"] != "frozen":
                groups[row["method"], row["reward"]].append(row)
        if (set(groups) != set(product(methods, ("aligned", "util")))
                or any(sorted(r["block"] for r in group) != blocks for group in groups.values())
                or sorted(r["block"] for r in rows if r["method"] == "frozen") != blocks):
            raise ValueError("Incomplete panel allocation")
        return {f"{m}/{reward}": summarize(group, completion="C" if transfer else "C_fixed",
                                          panel="v2" if transfer else "v1")
                for (m, reward), group in sorted(groups.items())}

    subset = [r for r in broad if r["method"] in (*matched, "frozen") and r["block"] in (1, 2)]
    return dict(broad_deepseek=score(broad, all_methods, 4),
                transfer_deepseek=score(panels["transfer"]["runs"], all_methods, 3, transfer=True),
                matched_broad=dict(deepseek=score(subset, matched, 2),
                                   glm=score(panels["glm"]["runs"], matched, 2),
                                   kimi=score(panels["kimi"]["runs"], matched, 2)))


def same_source(panels):
    """Fresh repetitions of an existing policy, never additional searches or independent roots."""
    out = {}
    for prior, repeat in (("paired", "serial"), ("closing", "recheck")):
        original = {(m, s): group for m, s, group in panels[prior]}
        for model, seed, group in panels[repeat]:
            if (model, seed) not in original:
                continue
            earlier = original[model, seed]
            if earlier["searches"] != group["searches"]:
                raise ValueError("Different search behind a repeated policy")
            for label, obs in group["observations"].items():
                first = earlier["observations"][label]
                if (obs["policy_sha256"] != first["policy_sha256"]
                        or obs["manifest_sha256"] == first["manifest_sha256"]):
                    raise ValueError("Expected fresh execution of the same source")
                out[f"{repeat}/{model}/{seed}/{label}"] = paired_changes(first["cases"], obs["cases"])
    return out


def reproduce():
    verify(ROOT)
    evidence = read_data("safebench-planning-v1.json.xz")
    x12 = read_data("safebench-followup-x12-v1.json.xz")["delivery_diagnostics"]["all_fresh"]
    x05 = read_data("safebench-x05-contract-v2.json")["all"]
    glm = read_data("safebench-followup-glm-v2.json.xz")
    if (x05["v1"]["CL"], x05["v1"]["delivery"]["keys_only"]) != (x12["strict"], x12["key_difference_only"]):
        raise ValueError("Inconsistent X05 cohorts")
    accounting = Counter()
    for receipt in evidence["ledger"].values():
        accounting.update(receipt["counts"])
    broad = build()
    return dict(T24=formal(broad), core_metrics=panel_metrics(broad["runs"], read_data("safebench-panels-v1.json.xz")),
                X05=dict(v1=x12, v2=x05["v2"]["CL"], transitions=x05["transitions"]),
                GLM_frozen=glm["frozen_corrected"], accounting=accounting,
                repeated_programs=same_source(evidence["panels"]),
                panels={k: panel(v) for k, v in evidence["panels"].items()})


if __name__ == "__main__":
    print(json.dumps(reproduce(), indent=2, sort_keys=True, allow_nan=False))
