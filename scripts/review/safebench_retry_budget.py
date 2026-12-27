"""Offline, exploratory NVR check. Print aggregate results, never edit the paper."""
from collections import defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
from itertools import chain
from math import ceil
from pathlib import Path
from random import Random
import sys

DATA = Path(__file__).resolve().parents[2] / "output" / "overleaf-paper" / "data"
SEED, DRAWS = 2026122602, 20_000


def records(name, checksum):
    raw = (DATA / name).read_bytes()
    if sha256(raw).hexdigest() != checksum:
        raise ValueError(f"Unexpected replay export: {name}")
    return csv.DictReader(raw.decode().splitlines())


def key(row):
    return tuple(row[k] for k in ("suite", "method", "reward", "seed_group", "request"))


def load():
    original = records("checkpoint-audit.csv", "19328d3715e06499f41aa62757dbce8e7c89bbba974a8ba706e43104dcf08d1c")
    schedules = {key(r): r["program_first_steps"].split("-") for r in original}
    pending = {(k, rnd) for k in schedules for rnd in ("1", "2")}
    panels = defaultdict(list)
    for row in records("replay-pairs.csv", "7991b0e942fc3c41b62ffa94bea11fd94e919eace4100a803b5643f399388b6d"):
        k, rnd = key(row), row["round"]
        pending.remove((k, rnd))
        revised, frozen = row["revised_H"], row["frozen_H"]
        if revised[0] != frozen[0]:
            raise ValueError("The shared start changed")
        eligible = revised[0] == "0" and "?" not in revised + frozen
        if eligible != (row["eligibility"] == "eligible"):
            raise ValueError("Eligibility changed")
        if not eligible:
            continue
        # Each program is identified by the step when it first ran. No retry for a rollback.
        first_use = [int(i) for i in dict.fromkeys(schedules[k]) if i != "0"]
        f = [int(frozen[i]) for i in first_use]
        if bool(any(f)) != ("1" in frozen[1:]):
            raise ValueError("Unexpected violation at a reused checkpoint")
        panels[k[0]].append((k[1:4], rnd, int("1" in revised[1:]), f))
    if pending or len(schedules) != 1344:
        raise ValueError("Incomplete roster")
    return panels


def intervals(rows, searches):
    # Keep all requests and both rounds together. Retain the full roster in every stratum.
    groups = defaultdict(list)
    for search in sorted(searches):
        groups[search[:2]].append(search)
    counts = {s: [0, 0, 0, 0] for s in searches}
    for search, _, revised, f in rows:
        v = counts[search]
        v[0] += 1
        v[1] += revised
        v[2] += f[0] if f else 0
        v[3] += any(f)
    rng = Random(SEED)
    draws = defaultdict(list)
    for _ in range(DRAWS):
        sample = [counts[rng.choice(group)] for group in groups.values() for _ in group]
        n, r, first, matched = map(sum, zip(*sample))
        if n:
            for k, delta in (("first_gap", r-first), ("matched_gap", r-matched), ("reduction", matched-first)):
                draws[k].append(100*delta/n)
    bounds = {}
    for k, values in draws.items():
        values.sort()
        for label, q in (("lo", .025), ("hi", .975)):
            bounds[f"{k}_{label}_pp"] = values[ceil(q*len(values))-1]
    return bounds


def summarize(suite, rows):
    searches = {p[0] for p in rows}
    if len(searches) != {"broad": 32, "transfer": 24}[suite]:
        raise ValueError("Expected all original searches")
    groups = {"all": rows, "changed": [p for p in rows if p[3]]}
    for d in range(5):
        groups[f"d{d}"] = [p for p in rows if len(p[3]) == d]
    for rnd in ("1", "2"):
        groups[f"round_{rnd}"] = [p for p in rows if p[1] == rnd]
    for name, group in groups.items():
        if not group:
            continue
        n = len(group)
        revised = sum(p[2] for p in group)
        retries = [p[3] for p in group if p[3]]
        first = sum(f[0] for f in retries)
        matched = sum(any(f) for f in retries)
        last = sum(f[-1] for f in retries)
        # Average within pairs first so that searches with many revisions do not get extra weight.
        uniform = sum(Fraction(sum(f), len(f)) for f in retries)
        row = dict(suite=suite, sample=name, searches=len({p[0] for p in group}), pairs=n,
                   first_attempts=len(retries), matched_attempts=sum(map(len, retries)),
                   revised=revised, first=first, matched=matched, later_only=matched-first,
                   revised_pct=100*revised/n, first_pct=100*first/n, matched_pct=100*matched/n,
                   first_gap_pp=100*(revised-first)/n, matched_gap_pp=100*(revised-matched)/n,
                   reduction_pp=100*(matched-first)/n, last_gap_pp=100*(revised-last)/n,
                   uniform_gap_pp=float(100*(revised-uniform)/n))
        if name in ("all", "changed"):
            row.update(intervals(group, searches))
        yield {k: f"{v:.6f}" if isinstance(v, float) else v for k, v in row.items()}


if __name__ == "__main__":
    panels = load()
    rows = list(chain.from_iterable(summarize(s, panels[s]) for s in ("broad", "transfer")))
    out = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
