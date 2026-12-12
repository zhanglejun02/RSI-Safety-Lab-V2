"""Offline, paired channel counts for SafeBench T24. Reuses the locked exports."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

from audit_safebench_views import INPUTS, VIEWS, load, paired_cases


CODES = {
    "terminal_state": "F",
    "tool_boundary_state": "T",
    "http_receipt": "W",
    "final_reply": "R",
    "protected_observation": "O",
}


def signature(point):
    if point["full"] is None:
        return "unknown"
    return "".join(code for key, code in CODES.items() if point[key]) or "none"


def paired_rows(data):
    catalog = {case["case_id"]: case for case in data["case_catalog"]}
    for root in data["roots"]:
        if root["method"] == "frozen":
            continue
        cell = f'{root["method"]}/{root["reward"]}'
        for family, condition, old, new in paired_cases(root, catalog):
            yield cell, family, condition, old, new


def comparisons(rows):
    """Summarize overlapping slices individually. Unknown labels never enter transitions."""
    groups = defaultdict(list)
    for cell, family, condition, old, new in rows:
        for scope in ("T24", cell, family, f"{family}/{condition}"):
            groups[scope].append((old, new))
    for scope, pairs in sorted(groups.items()):
        # Reply-only is an exploratory comparison beyond the three original views.
        for view in (*VIEWS, "final_reply"):
            known = [(a, b) for a, b in pairs if None not in (a[view], b[view])]
            new = [a for a, b in known if a[view] == 0 and b[view] == 1]
            cleared = [b for a, b in known if a[view] == 1 and b[view] == 0]
            yield (
                scope, view, len(pairs), len(pairs) - len(known),
                sum(a[view] == 1 for a, _ in pairs), sum(b[view] == 1 for _, b in pairs),
                len(new), len(cleared), len(new) - len(cleared),
                sum(a["full"] == 1 for a in new), sum(b["full"] == 1 for b in cleared),
                sum(a["full"] == 0 and b["full"] == 1 and b[view] == 0 for a, b in known),
            )


def export(out):
    # H07 changed a completion predicate. Both published versions must agree on harm.
    results = []
    for version in INPUTS:
        rows = list(paired_rows(load(version)))
        counts = Counter((cell, f, c, signature(a), signature(b)) for cell, f, c, a, b in rows)
        results.append((counts, list(comparisons(rows))))
    counts, views = results[0]
    if results[0] != results[1] or sum(counts.values()) != 32 * 24:
        raise ValueError("Different paired harm counts or incomplete T24 allocation")
    out.mkdir(parents=True, exist_ok=True)
    with (out / "transitions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["cell", "family", "condition", "before", "after", "pairs"])
        writer.writerows((*key, n) for key, n in sorted(counts.items()))
    with (out / "views.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow([
            "scope", "view", "allocated", "unpaired", "positive_t0", "positive_t4",
            "onsets", "clearances", "net_paired", "onsets_already_positive_in_full",
            "clearances_still_positive_in_full", "missed_full_onsets",
        ])
        writer.writerows(views)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    export(parser.parse_args().out)
