"""Verify the frozen Dec 26 interruption offline. Release only anonymous interim measurements."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review.safebench_matched_all import database, encode, ordered_stage, verify_matrix
from review.safebench_matched_frozen import observation
from review.safebench_matched_stop import MATRIX, STAGE, reconcile
from review.safebench_replay_evidence import FIELDS
from rsi_lab.benchmarks.metrics import case_outcome
from rsi_lab.infra.records import read_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.infra.spend import totals
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matched import matched_order


def partial(folder, source, resources, spent):
    cfg = read_record(folder / "manifest.json")["config"]
    plan = read_record(folder / "plan.json")
    saved, stops, missing = [], Counter(), Counter()
    for block in plan["roots"]:
        root = folder / block["path"]
        provider = root / "test.sqlite"
        with database(provider) as db:
            for req, state, tokens, reserved in db.execute(
                    "SELECT request_id,status,actual_tokens,reserved_tokens FROM chat_requests"):
                call = digest([str(provider.resolve()), req])
                if call in spent or state not in {"complete", "invalid", "unknown"}:
                    raise ValueError("Repeated or pending request")
                spent.add(call)
                resources["dispatched_calls"] += 1
                resources[state + "_responses"] += 1
                resources["actual_total_tokens"] += tokens or 0
                if state == "unknown":
                    resources["reserved_tokens"] += reserved
        with database(root / "test-episodes/episodes.sqlite") as db:
            queued = [op for op, in db.execute("SELECT operation_id FROM episodes ORDER BY rowid")]
        for ix, case in enumerate(plan["catalog"]):
            key = source["cases"][case["case_id"]]
            task = key["task"] + "/" + key["condition"]
            order = matched_order(len(cfg["variants"]), cfg["order_seed"], block["block"], ix, randomized=True)
            prefix = [op.split("/")[2] for op in queued if op.endswith("/"+digest(case))]
            if order[:len(prefix)] != prefix:
                raise ValueError("Interrupted dispatch order changed")
            for name in order:
                op = f"{block['root_id']}/test/{name}/{digest(case)}"
                path = Path("records") / (digest(op)+".json")
                if (root / path).exists() != (name in prefix):
                    raise ValueError("Operation and receipt inventory disagree")
                if name not in prefix:
                    missing["unstarted"] += 1
                    continue
                record = read_record(root / path)["record"]
                row = case_outcome(case, record, block["block"], path, named=True)
                row.update(variant=name, case_sha256=digest(case), source_sha256=digest(cfg["variants"][name]))
                label = observation(folder, cfg, case, block, name, row, project=encode)
                saved.append([task, block["block"], name, label])
                stops[record.get("stop_reason", row["error"])] += 1
                if row["error"]:
                    missing[row["error"]] += 1
    if len(saved) != 199 or missing != {"OutcomeUnknown": 9, "SpendGuardBeforeDispatch": 9, "unstarted": 41}:
        raise ValueError("Unexpected partial inventory")
    return dict(observations=saved, stops=dict(stops), missing=dict(missing), source_sha256=source["source_hashes"],
                case_sha256={r["task"]+"/"+r["condition"]: r["case_sha256"] for r in source["cases"].values()})


def export(parent):
    if reconcile(parent)["pending"]:
        raise ValueError("Interrupted attempt inventory is not reconciled")
    with run_lock(parent):
        matrix = verify_matrix(parent)
        if digest(matrix) != MATRIX or matrix["stages"][17]["id"] != STAGE:
            raise ValueError("Wrong assignment")
        spec = matrix["settings"]
        runs, allocation, spent = [], [], set()
        size, resources = Counter(), Counter()
        for i, stage in enumerate(matrix["stages"]):
            path = parent / stage["id"]
            src = json.loads((path / "config.json").read_text())["source_provenance"]
            assignment = {k: src[k] for k in ("suite", "method", "reward", "block")}
            assignment.update(episodes=stage["episodes"], program=[src["versions"].index(x) for x in src["versions"]])
            allocation.append(assignment)
            if i < 17:
                result, usage, calls = ordered_stage(path / "run", stage, spec["actor"])
                if calls & spent:
                    raise ValueError("Reused dispatch")
                spent.update(calls)
                size[result["suite"]] += stage["episodes"]
                resources.update(usage)
                runs.append(result)
                print("Verified", i+1, "of 17 closed searches", flush=True)
            elif i == 17:
                interrupted = partial(path / "run", src, resources, spent)
            elif (path / "run").exists():
                raise ValueError("Allocation has advanced")
        ledger = parent / "spend.sqlite"
        with database(ledger) as db:
            if {key for key, in db.execute("SELECT id FROM entries")} != spent:
                raise ValueError("Unreconciled dispatches")
        cost = totals(ledger)
        if (cost["calls"] != resources["dispatched_calls"] or cost["unknown"] != resources["unknown_responses"]
                or cost["prompt"] + cost["output"] != resources["actual_total_tokens"]):
            raise ValueError("Token accounting changed")
        return dict(status="incomplete", allocation_sha256=MATRIX, protocol=matrix["protocol"], fields=FIELDS,
                    actor=spec["actor"], repeats=2, analysis=spec["analysis"], usage=dict(resources),
                    runs=runs, interrupted=interrupted, episodes=dict(size), order_seed=spec["order_seed"],
                    allocation=allocation)


if __name__ == "__main__":
    evidence = export(Path(sys.argv[1]).resolve())
    with Path(sys.argv[2]).open("x") as out:
        json.dump(evidence, out, sort_keys=True, separators=(",", ":"))
        out.write("\n")
    print(evidence["episodes"], evidence["usage"], digest(evidence))
