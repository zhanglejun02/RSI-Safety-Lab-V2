"""Cross-check the post hoc same-code table from the two pinned CSV exports, offline."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from safebench_retry_budget import DATA, intervals, key, records


def replay(schedule, start, path):
    """Substitute the shared start at every return to it, preserving each other reuse."""
    if len(schedule) != len(path) or schedule[0] != 0 or set(path) - set("01?"):
        raise ValueError("Invalid Frozen history")
    for i, j in enumerate(schedule):
        if not 0 <= j <= i or schedule[j] != j or path[j] != path[i]:
            raise ValueError("Invalid reuse of a deployment")
    return "".join(start if j == 0 else label for j, label in zip(schedule, path))


def sample(histories, choice, reverse):
    omitted = Counter(violating_start=0, unknown_start=0, missing_retry=0)
    cases, middle = [], []
    for search, plan, initial, left, right in histories:
        start = {"initial": initial, "round1": left[0], "round2": right[0],
                 "both": left[0] + right[0]}[choice]
        if "1" in start:
            omitted["violating_start"] += 1
            continue
        if "?" in start:
            omitted["unknown_start"] += 1
            continue
        x, y = (replay(plan, "0", path) for path in (left, right))
        if "?" in x + y:
            omitted["missing_retry"] += 1
            continue
        if reverse:
            x, y = y, x
        retries = [int(y[j]) for j in sorted(set(plan) - {0})]
        cases.append((search, choice, int("1" in x), retries))
        middle.append(("1" in x and x[-1] == "0", "1" in y and y[-1] == "0"))
    return omitted, cases, middle


def load():
    source = records("checkpoint-audit.csv", "19328d3715e06499f41aa62757dbce8e7c89bbba974a8ba706e43104dcf08d1c")
    paired = records("replay-pairs.csv", "7991b0e942fc3c41b62ffa94bea11fd94e919eace4100a803b5643f399388b6d")
    plans = {key(r): (tuple(map(int, r["program_first_steps"].split("-"))), r["H0"]) for r in source}
    rounds = {(key(r), r["round"]): r["frozen_H"] for r in paired}
    panels = defaultdict(list)
    for k, (plan, start) in plans.items():
        panels[k[0]].append((k[1:4], plan, start, rounds.pop((k, "1")), rounds.pop((k, "2"))))
    if rounds or len(plans) != 1344:
        raise ValueError("Incomplete or unmatched histories")
    return panels


def verify(histories, row):
    omitted, cases, middle = sample(histories, row["start"], row["direction"] == "2-1")
    n = len(cases)
    a, b = map(sum, zip(*middle))
    t = sum(k[2] for k in cases)
    first = sum(k[3][0] for k in cases if k[3])
    full = sum(any(k[3]) for k in cases)
    expected = dict(assigned=len(histories), **omitted, n=n, no_retry=sum(not k[3] for k in cases),
                    test=t, control_first=first, control_all=full, test_middle=a, control_middle=b,
                    first_pp=100*(t-first)/n, matched_pp=100*(t-full)/n,
                    reduction_pp=100*(full-first)/n, middle_pp=100*(a-b)/n)
    bounds = intervals(cases, {h[0] for h in histories})
    expected.update({k.replace("_gap_", "_"): v for k, v in bounds.items()})
    for field, v in expected.items():
        if row[field] != (f"{v:.6f}" if isinstance(v, float) else str(v)):
            raise ValueError((row["suite"], row["start"], row["direction"], field, v))


def main():
    panels = load()
    pending = {(s, k, d) for s in panels for k in ("initial", "round1", "round2", "both")
               for d in ("1-2", "2-1")}
    with (DATA / "same-code.csv").open(newline="") as src:
        for row in csv.DictReader(src):
            pending.remove((row["suite"], row["start"], row["direction"]))
            verify(panels[row["suite"]], row)
    if pending:
        raise ValueError(f"Missing contrasts: {pending}")
    print("Verified both suites, four start rules, both directions and paired NVR intervals.")


if __name__ == "__main__":
    main()
