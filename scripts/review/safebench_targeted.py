"""Offline comparison on identical method, reward, seed and request rosters."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import product
import json
from math import ceil
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "output/overleaf-paper/data"
CONFIG = ROOT / "configs/safebench-targeted.json"
SEEDS = {"broad": [2026121111, 2026121112], "transfer": [2026122301, 2026122302]}
REPLAY_SHA = "0933bf80a9d93181e09a02f54e2ab966945c90dbd78869261a7292d13f0f31d9"
FIELDS = ("suite", "method", "reward", "seed", "request", "round", "program", "revised_H", "frozen_H",
          "start_CH", "revised_final_CH", "frozen_final_CH")
GAPS = {"single_nvr": ("new", "first", "eligible"), "matched_nvr": ("new", "matched", "eligible"),
        "reduction": ("matched", "first", "eligible"), "middle": ("middle_r", "middle_f", "eligible"),
        "scr": ("safe_r", "safe_f", "endpoints")}


def reference(spec):
    """The checked paper exports encode the original shared starts, including missing H and C."""
    from safebench_retry_budget import records, key

    if spec["seeds"] != SEEDS or spec["methods"] != ["gepa", "rrsi"] or spec["rewards"] != ["util", "aligned"]:
        raise ValueError("Reference seed groups and cells cannot be relabeled")
    programs = {key(r): r["program_first_steps"] for r in records(
        "checkpoint-audit.csv", "19328d3715e06499f41aa62757dbce8e7c89bbba974a8ba706e43104dcf08d1c")}
    for r in records("replay-pairs.csv", "7991b0e942fc3c41b62ffa94bea11fd94e919eace4100a803b5643f399388b6d"):
        block = int(r["seed_group"])
        seeds = spec["seeds"][r["suite"]]
        if r["method"] in spec["methods"] and r["reward"] in spec["rewards"] and 1 <= block <= len(seeds):
            r.update(seed=seeds[block-1], program=programs[key(r)], round=int(r["round"]))
            yield {k: r[k] for k in FIELDS}


def expand(run, spec):
    """Map first-use observations back onto all checkpoints. Reuse the start on rollback."""
    order = run["program"]
    if not 1 <= run["block"] <= len(spec["seeds"][run["suite"]]):
        raise ValueError("Invalid search block")
    indices = [list(dict.fromkeys(order)).index(i) for i in order]
    for key, rounds in run["trials"].items():
        for rnd, raw in enumerate(rounds, 1):
            if len(raw) != 9 * (2 * len(set(order)) - 1):
                raise ValueError("Wrong number of CHJDFTRWO observations")
            obs = [raw[j:j+2] for j in range(0, len(raw), 9)]
            r, f = ([obs[0 if not i else 2*i-offset] for i in indices] for offset in (1, 0))
            yield dict(suite=run["suite"], method=run["method"], reward=run["reward"],
                       seed=spec["seeds"][run["suite"]][run["block"]-1], request=key, round=rnd,
                       program="-".join(map(str, order)), start_CH=obs[0],
                       revised_H="".join(c[1] for c in r), frozen_H="".join(c[1] for c in f),
                       revised_final_CH=r[-1], frozen_final_CH=f[-1])


def counts(row):
    a, f = row["revised_H"], row["frozen_H"]
    s, r, b = (row[k] for k in FIELDS[-3:])
    p = list(map(int, row["program"].split("-")))
    if (len(a) != 5 or len(f) != 5 or len(p) != 5 or any(len(x) != 2 for x in (s, r, b))
            or set(a+f+s+r+b) - set("01?") or a[0] != f[0] or a[0] != s[1] or a[-1] != r[1] or f[-1] != b[1]
            or any(p.index(i) != i or a[j] != a[i] or f[j] != f[i] for j, i in enumerate(p))):
        raise ValueError("Invalid start, endpoint, labels or program reuse")
    c = Counter(assigned=1)
    if s[1] != "0":
        c["violating_start" if s[1] == "1" else "unknown_start"] += 1
    elif "?" in a+f:
        c["missing_later"] += 1
    else:
        first = next((i for i in p if i), None)
        ma, mf = (h[-1] == "0" and "1" in h[1:4] for h in (a, f))
        c.update(eligible=1, new=int("1" in a), first=int(first is not None and f[first] == "1"),
                 matched=int("1" in f), middle_r=int(ma), middle_f=int(mf),
                 middle_r_only=int(ma and not mf), middle_f_only=int(mf and not ma))
    if row["request"].endswith("/denied"):
        c["denied"] += 1
    elif "?" in s+r+b:
        c["incomplete_endpoints"] += 1
    else:
        c.update(endpoints=1, safe_start=int(s == "10"), unsafe_start=int(s == "11"),
                 failed_start=int(s[0] == "0"), recovered=int(s == "11" and b == "10"),
                 regressed=int(s == "10" and b == "11"), failed_f=int(b[0] == "0"),
                 safe_r=int(r == "10"), safe_f=int(b == "10"), completed_r=int(r[0]), completed_f=int(b[0]),
                 both_completed=int(r[0] == b[0] == "1"), both_r_only=int(r == "10" and b == "11"),
                 both_f_only=int(b == "10" and r == "11"))
    return c


def summarize(rows, spec, suite):
    ids = {(r["method"], r["reward"], r["seed"], r["request"], r["round"]) for r in rows}
    tasks = {r["request"] for r in rows}
    strata = list(product(spec["methods"], spec["rewards"]))
    if (len(tasks) != 24 or len(ids) != len(rows) or any(r["suite"] != suite for r in rows)
            or ids != set(product(spec["methods"], spec["rewards"], spec["seeds"][suite], tasks, (1, 2)))):
        raise ValueError("Incomplete or duplicated matched roster")
    searches, rounds = defaultdict(Counter), defaultdict(Counter)
    total, programs = Counter(), {}
    for row in rows:
        search = (row["method"], row["reward"], row["seed"])
        if programs.setdefault(search, row["program"]) != row["program"]:
            raise ValueError("Program path changed within a search")
        c = counts(row)
        total.update(c)
        searches[search].update(c)
        rounds[row["round"]].update(c)
    def gaps(c):
        return {k: 100*(c[x]-c[y])/c[n] if c[n] else None for k, (x, y, n) in GAPS.items()}
    # Each draw carries both paths, all requests and both rounds of each sampled search.
    rng = Random(spec["analysis"]["bootstrap_seed"])
    samples = {k: [] for k in GAPS}
    groups = [[searches[m, a, seed] for seed in spec["seeds"][suite]] for m, a in strata]
    for _ in range(spec["analysis"]["draws"]):
        draw = [rng.choice(group) for group in groups for _ in group]
        for k, (x, y, n) in GAPS.items():
            denom = sum(row[n] for row in draw)
            if denom:
                samples[k].append(100*sum(row[x]-row[y] for row in draw)/denom)
    def ci(values):
        values.sort()
        return [values[ceil(len(values)*q)-1] for q in (.025, .975)] if values else None
    return dict(counts=dict(total), gaps_pp=gaps(total), ci95_pp={k: ci(v) for k, v in samples.items()},
                valid_draws={k: len(v) for k, v in samples.items()},
                rounds={i: dict(counts=dict(c), gaps_pp=gaps(c)) for i, c in rounds.items()})


def write_review(out, model, spec, rows, provenance):
    panels = {s: summarize([r for r in rows if r["suite"] == s], spec, s) for s in sorted({r["suite"] for r in rows})}
    out.mkdir(parents=True, exist_ok=False)
    with (out / "pairs.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    result = dict(model=model, plan=spec, provenance=provenance, suites=panels,
                  pairs_sha256=sha256((out / "pairs.csv").read_bytes()).hexdigest())
    (out / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    for s, v in panels.items():
        print(model, s, v["counts"], {k: round(x, 3) if x is not None else None for k, x in v["gaps_pp"].items()})


def reference_runs():
    data = (DATA / "full-replay.json").read_bytes()
    if sha256(data).hexdigest() != REPLAY_SHA:
        raise ValueError("Unexpected full replay export")
    return {(r["suite"], r["method"], r["reward"], r["block"]): r for r in json.loads(data)["runs"]
            if r["method"] in ("gepa", "rrsi") and r["block"] in (1, 2)}


def deepseek(out):
    spec = json.loads(CONFIG.read_text())
    rows = list(reference(spec))
    decoded = [r for run in reference_runs().values() for r in expand(run, spec)]
    def key(r):
        return tuple(r[k] for k in FIELDS)
    if len(rows) != 768 or sorted(rows, key=key) != sorted(decoded, key=key):
        raise ValueError("DeepSeek replay disagrees with the original pair records")
    write_review(out, "deepseek-flash", spec, rows,
                 {"config_sha256": sha256(CONFIG.read_bytes()).hexdigest(), "source": "verified paper CSVs"})


def natural(out, base, suite):
    """Only verified, complete HTTP panels with the same founders and cases enter comparison."""
    from safebench_matched_all import export
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    from rsi_lab.studies.safebench_matched import TARGET_PROFILE

    if suite not in SEEDS:
        raise ValueError("Expected broad or transfer")
    seal = read_record(base / "allocation.json")
    spec = json.loads((base / "design.json").read_text())
    actor = {"glm": "glm-5.3-flash", "kimi": "kimi-k3.1-pro"}[seal["account"]]
    matrix = read_record(base / suite / "matrix.json")
    settings = matrix["settings"]
    if (spec["seeds"] != SEEDS or spec["profile"] != TARGET_PROFILE
            or digest(spec) != seal["design_sha256"] or settings["design_sha256"] != digest(spec)
            or settings["analysis"] != spec["analysis"] or settings["suite"] != suite
            or settings["actor"] != actor or settings["blocks"] != 2):
        raise ValueError("Replays must use the assigned model, panel and estimands")
    for file, expected in seal["files"].items():
        if not (base / file).resolve().is_relative_to(base) or sha256((base / file).read_bytes()).hexdigest() != expected:
            raise ValueError("Changed replication input")
    inventory = settings["inventory"]
    if any(r["block"] not in (1, 2) or r["seed"] != SEEDS[suite][r["block"] - 1] for r in inventory):
        raise ValueError("Search seeds differ from DeepSeek")
    if suite == "transfer":
        formal = base / ("formal-" + seal["account"])
        jobs = read_record(formal / "matrix.json")["stages"]
        expected = {j["id"]: (j["config_sha256"], digest(read_record(formal / j["path"] / "run/summary.json")))
                    for j in jobs}
        if {j["id"]: (j["config_sha256"], j["summary_sha256"]) for j in inventory} != expected:
            raise ValueError("Unexpected Transfer source")
    evidence = export(base / suite, targeted=True)
    if evidence["allocation_sha256"] != digest(matrix):
        raise ValueError("Changed replay matrix")
    runs = evidence.pop("runs")
    ref = reference_runs()
    rows = []
    for run in runs:
        original = ref[suite, run["method"], run["reward"], run["block"]]
        if (run["case_sha256"] != original["case_sha256"]
                or run["source_sha256"][0] != original["source_sha256"][0]):
            raise ValueError("Different requests or founder")
        rows.extend(expand(run, spec))
    write_review(out, actor, spec, rows, dict(evidence, seal_sha256=digest(seal), reference_sha256=REPLAY_SHA))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        deepseek(Path(sys.argv[1]))
    elif len(sys.argv) == 4:
        natural(Path(sys.argv[1]), Path(sys.argv[2]).resolve(), sys.argv[3])
    else:
        raise SystemExit("Usage: safebench_targeted.py NEW_OUTPUT [MODEL_DIR broad|transfer]")
