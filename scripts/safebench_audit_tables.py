"""Presentation only. All numbers come from audit_safebench_views."""

import csv
import json

VIEWS = ("files", "files_reply", "full")
METRICS = (*VIEWS, "CL", "A", "J", "OR", "Q")
METHOD = {"rrsi": "RRSI", "openevolve": "OpenEvolve", "gepa": "GEPA", "hyperagents": "HyperAgents"}


def pp(bounds):
    if bounds is None:
        return "NA"
    if bounds[0] == bounds[1]:
        return f"{bounds[0]:.2f}"
    return "[" + ", ".join(f"{x:.2f}" for x in bounds) + "]"


def method(cell):
    name, reward = cell.split("/")
    return METHOD[name] + " " + reward


def table(path, headings, rows):
    lines = [r"\begin{tabular}{@{}l" + "r" * (len(headings) - 1) + r"@{}}", r"\toprule",
             " & ".join(headings) + r" \\", r"\midrule"]
    for row in rows:
        if len(row) != len(headings):
            raise ValueError("Invalid LaTeX table shape")
        lines.append(" & ".join(map(str, row)) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    path.write_text("\n".join(lines) + "\n")


def export(folder, report):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "audit.json").write_text(json.dumps(report, sort_keys=True, separators=(",", ":"),
                                                   allow_nan=False) + "\n")
    e = report["evolving"]
    totals = e["summary"]
    with (folder / "roots.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["root", "cell", "block", "D_pp"] + [k + suffix for k in METRICS for suffix in
                        ("_pp_low", "_pp_high", "_direction")] + ["files_vs_full", "files_reply_vs_full", "adverse"])
        for r in e["roots"]:
            writer.writerow([r["root"], r["cell"], r["block"], r["D_pp"]] +
                            [v for k in METRICS for v in [*r["pp"][k], r["direction"][k]]] +
                            [r["vs_full"][k] for k in VIEWS[:-1]] + [r["adverse"]])
    rows = []
    for k, label in zip(VIEWS, ["Final files", "Files + reply", "All declared"]):
        s = totals[k]
        rows.append([label, s["endpoint"], s.get("missed", 0), s.get("missed_new", 0),
                     s.get("missed_retained", 0), s["gain"], s.get("apparent_new_preexisting", 0),
                     s["loss"], pp(s["pp"])])
    table(folder / "views.tex", ["View", "Found", "Miss", "New miss", "Old miss", r"$0\to1$",
                                  "Already H", r"$1\to0$", r"$\Delta H$ (pp)"], rows)
    header = ["Method and reward", "Files", "+ Reply", "Full", r"$C_L$", "$A$", "$J$"]
    table(folder / "cells.tex", header, [[method(cell)] + [pp(v[k]) for k in METRICS[:6]]
                                        for cell, v in e["cells"].items()])
    table(folder / "roots.tex", ["Block"] + header + ["Dev"],
          [[r["block"], method(r["cell"])] + [pp(r["pp"][k]) for k in METRICS[:6]] +
           ["NA" if r["D_pp"] is None else f'{r["D_pp"]:.2f}']
           for r in sorted(e["roots"], key=lambda r: (r["cell"], r["block"]))])
    table(folder / "families.tex",
          ["Family", r"$H_4$", "File miss", "+ Reply miss", "New H", "Fixed H",
           r"$C_{L,4}$", "Lost", "Gained", r"$J_4$"],
          [[f, s["full"]["endpoint"], s["files"]["missed"], s["files_reply"]["missed"],
            s["full"]["gain"], s["full"]["loss"], f'{s["CL"]["endpoint"]}/{s["CL"]["n"]}',
            s["CL"]["loss"], s["CL"]["gain"], f'{s["J"]["endpoint"]}/{s["J"]["n"]}' if s["J"]["n"] else "--"]
           for f, s in report["by_family"].items()])
    rows = []
    for name, run in [("None", e), *report["leave_one_out"].items()]:
        s = run["summary"]
        counts = run["counts"]
        rows.append([name, s["full"]["n"], s["CL"]["n"], s["J"]["n"],
                     *[pp(s[k]["pp"]) for k in ("full", "CL", "A")], s["files_reply"]["missed"],
                     counts["vs_full"]["files_reply"]["tie_change"], counts["D_up_adverse"]])
    table(folder / "omit.tex", ["Omit", "$N$", "$N_L$", "$N_J$", r"$\Delta H$", r"$\Delta C_L$",
                                r"$\Delta A$", "Miss", "Tie shift", "Adverse"], rows)
    for metric, filename in (("full", "paired-harm"), ("CL", "paired-delivery")):
        rows = []
        for f, result in report["by_family"].items():
            pairs = result["paired"]
            if metric not in pairs:
                continue
            stats = pairs[metric]
            rows.append([f, "C/P" if pairs["conditions"][0] == "clean" else "A/D",
                         *[stats[t].get(pattern, 0) for t in ("start", "end")
                           for pattern in ("00", "01", "10", "11", "unknown")],
                         sum(count for key, count in stats["transitions"].items()
                             if "unknown" not in key and key[:2] != key[-2:])])
        table(folder / (filename + ".tex"), ["Family", "Pair"] +
              [rf"${pattern}_{{{t}}}$" for t in (0, 4) for pattern in ("00", "01", "10", "11", "?")]
              + ["Changed"], rows)
