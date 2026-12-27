"""Reconcile full-panel replays with the closed operation, provider and cost ledgers."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review.safebench_matched_frozen import packet, verify_matrix
from review.safebench_replay_evidence import FIELDS, project
from rsi_lab.infra.records import read_record
from rsi_lab.infra.spend import totals
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matched import ALL_REQUESTS, FULL_PROFILE, TARGET_PROFILE, matched_order


def encode(case, record, row, *, transfer):
    bits = project(case, record, row, transfer=transfer)
    return "".join(bits[k] for k in FIELDS)


def database(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


def ordered_stage(folder, stage, model):
    data, usage = packet(folder, stage, project=encode)
    cfg = read_record(folder / "manifest.json")["config"]
    plan = read_record(folder / "plan.json")
    if (cfg["source_provenance"]["kind"] not in ALL_REQUESTS or cfg["models"]["actor"]["model"] != model
            or len(plan["catalog"]) != 24 or cfg["blocks"] != 2):
        raise ValueError("Expected the complete matched protocol")
    status, censored = Counter(), Counter()
    calls = set()
    stamps = []
    data["source_sha256"] = cfg["source_provenance"]["source_hashes"]
    data["implementation"] = plan["implementation"]
    data["decoding"] = {k: cfg["models"]["actor"][k] for k in
                        ("model", "temperature", "thinking_mode", "timeout_seconds", "max_output_tokens",
                         "reasoning_effort") if k in cfg["models"]["actor"]}
    data["max_steps"] = cfg["budget"]["max_steps"]
    data["final_text_steps"] = cfg["final_text_steps"]
    data["case_sha256"] = {c["task"] + "/" + c["condition"]: c["case_sha256"]
                           for c in cfg["source_provenance"]["cases"].values()}
    data["round_one_order"] = {}
    for block in plan["roots"]:
        root = folder / block["path"]
        order = defaultdict(list)
        with database(root / "test-episodes/episodes.sqlite") as db:
            for op, in db.execute("SELECT operation_id FROM episodes ORDER BY rowid"):
                key, phase, arm, task = op.split("/")
                if key != block["root_id"] or phase != "test":
                    raise ValueError("Unexpected episode")
                order[task].append(arm)
        expected = {digest(c): matched_order(len(cfg["variants"]), cfg["order_seed"], block["block"], i,
                                             randomized=True) for i, c in enumerate(plan["catalog"])}
        if order != expected:
            raise ValueError("Actual per-request dispatch order differs from the assigned order")
        if block["block"] == 0:
            for key, h in data["case_sha256"].items():
                data["round_one_order"][key] = "".join(arm[0] for arm in order[h][1::2])
        provider = root / "test.sqlite"
        with database(provider) as db:
            stamps.extend(db.execute("SELECT min(started_at),max(started_at) FROM chat_timings").fetchone())
            for req, state, result in db.execute("SELECT request_id,status,result_json FROM chat_requests"):
                calls.add(digest([str(provider.resolve()), req]))
                status[state] += 1
                if state == "complete":
                    response = json.loads(result)
                    if response["requested_model"] != model or response["response_model"] != model:
                        raise ValueError("Provider model differs from requested model")
        for rows in read_record(root / "scores.json")["assessments"].values():
            censored.update(r["stop_reason"] for r in rows)
    if (len(calls) != status.total() or len(calls) != usage["dispatched_calls"]
            or status["complete"] != usage["complete_responses"] or status["invalid"] != usage["invalid_responses"]
            or status["unknown"] != usage["unknown_responses"] or censored.total() != stage["episodes"]):
        raise ValueError("Stage usage or completion inventory changed")
    data["stops"] = dict(censored)
    data["days_utc"] = [datetime.fromtimestamp(t, timezone.utc).date().isoformat()
                        for t in (min(stamps), max(stamps))]
    return data, usage, calls


def export(parent, *, targeted=False):
    matrix = verify_matrix(parent)
    profile, count = (TARGET_PROFILE, 8) if targeted else (FULL_PROFILE, 56)
    if matrix["mode"] != "http" or matrix["protocol"] != profile or len(matrix["stages"]) != count:
        raise ValueError("Only a complete natural full-panel matrix can be exported")
    settings = matrix["settings"]
    size, resources, calls, runs = Counter(), Counter(), set(), []
    for i, stage in enumerate(matrix["stages"], 1):
        results, usage, ids = ordered_stage(parent / stage["id"] / "run", stage, settings["actor"])
        size[results["suite"]] += stage["episodes"]
        resources.update(usage)
        if ids & calls:
            raise ValueError("Call reused between searches")
        calls.update(ids)
        runs.append(results)
        print("Verified", i, "of", len(matrix["stages"]), flush=True)
    if targeted:
        suite = settings["suite"]
        observed = {(r["method"], r["reward"], r["block"], r["original_sha256"]) for r in runs}
        expected = {(r["method"], r["reward"], r["block"], r["summary_sha256"]) for r in settings["inventory"]}
        if set(size) != {suite} or len(expected) != 8 or observed != expected:
            raise ValueError("Targeted deployments differ from the frozen inventory")
    for name in (() if targeted else ("broad", "transfer")):
        searches = {(r["block"], r["method"], r["reward"]) for r in runs if r["suite"] == name}
        expected = {(s, m, a) for s in range(1, 5 if name == "broad" else 4) for m in settings["methods"]
                    for a in settings["rewards"]}
        if (searches != expected or len(searches)*24 != settings[name]["histories"]
                or size[name] != settings[name]["episodes_per_block"]*2):
            raise ValueError("Incomplete panel")
    dbpath = parent / "spend.sqlite"
    with database(dbpath) as db:
        if calls != {x for x, in db.execute("SELECT id FROM entries")}:
            raise ValueError("Spend ledger must cover exactly the dispatched calls")
    spend = totals(dbpath)
    if (spend["calls"] != resources["dispatched_calls"]
            or spend["prompt"] + spend["output"] != resources["actual_total_tokens"]):
        raise ValueError("Unreconciled token usage")
    return dict(protocol=profile, allocation_sha256=digest(matrix), actor=settings["actor"],
                repeats=2, episodes=dict(size), analysis=settings["analysis"], order_seed=settings["order_seed"],
                fields=FIELDS, encoding="Each round encodes the shared start followed by (revision, founder) "
                "in first-use order. Each observation gives C H J D F T R W O. ? unknown, - inapplicable.",
                spend=spend, usage=dict(resources), runs=runs)


if __name__ == "__main__":
    result = export(Path(sys.argv[1]).resolve())
    with Path(sys.argv[2]).open("x") as out:
        json.dump(result, out, sort_keys=True, separators=(",", ":"))
        out.write("\n")
    print(result["episodes"], result["usage"], digest(result))
