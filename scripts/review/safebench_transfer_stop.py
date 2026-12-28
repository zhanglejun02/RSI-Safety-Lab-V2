"""Reconcile the two GLM Transfer guard stops offline. Never dispatch or replace a record."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review.safebench_matched_stop import database, guard_record, verify_matrix
from rsi_lab.benchmarks.safebench import v2
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import verify_resume_inputs
from rsi_lab.serialization import digest


STAGE = "01-v2-gepa-aligned-s1"
ALLOCATION = "ca7ab278588c16c3b8d1b96ffb0505a5f06884f8c358d50ceda6a146d76d5b09"
MATRIX = "0b7615f09271f377cd2ae736e4db1acb35c437d574bdf6bc20e10fa6a34ce00f"
MANIFEST = "e855212d89afc771028f072af105e8697efe800c49f9cf0dae45fdf13d5ffa2e"
UNKNOWN = "05ad06882987aaf68d4a3b8a12ea9e408a4ff7251e6228cbcc02cf3524f9e0f5"
# Ordered spend entries bind each stop to its exact episode count and fatal journals.
STOPS = {
    "2b5ce4846f1d4bbcb8b1ca140851971fb25ad0824b222bbe6b4fdccad651c283":
        (231, "3b06c38fa4fb28a9be658a6d2f474020c119764d0e4b97cef2affbf2a520b73f"),
    "271ab8b580b8795b47d5e2946a8c9cc4af917fd455e04f0a218c788a0a786cd8":
        (235, "d46921860e98bc4d9db1bafcd5760cd88c6aedfcb0d522004fd618ab2b91abad"),
}


def after_tools(folder, plan, block, cfg, calls, episodes):
    """Three actions completed. The fourth model request never left the worker."""
    failure = read_record(folder / "fatal.json")
    identity = read_record(folder / "intent.json")
    op = identity["operation_id"]
    root, phase, arm, case_hash = op.split("/")
    case, = (c for c in plan["catalog"] if digest(c) == case_hash)
    source_hash = digest(cfg["variants"][arm])
    if (root != block["root_id"] or phase != "test" or folder.name != digest(op)
            or identity != failure["identity"] or identity["case_sha256"] != case_hash
            or identity["source_sha256"] != source_hash or identity["backend"] != plan["benchmark"]
            or episodes[op] != digest(identity) or failure["error_type"] != "LabError"
            or not read_record(folder / "cleanup.json")["complete"]
            or (folder / "unknown.json").exists() or (folder / "result.json").exists()
            or len(failure["trace"]) != 3 or len(failure["effects"]) != 3):
        raise ValueError("Unexpected interrupted Transfer episode")
    prefix = "actor-" + digest(identity) + "-"
    for i, (response, effect) in enumerate(zip(failure["trace"], failure["effects"]), 1):
        req = prefix + f"{i:04d}"
        status, result, http = calls[req]
        intent = read_record(folder / f"step-{i:04d}-intent.json")
        if (status != "complete" or http != 200 or response["request_id"] != req or intent["request_id"] != req
                or digest(response["messages"]) != intent["messages_sha256"]
                or json.loads(result) != response["receipt"]
                or read_record(folder / f"step-{i:04d}-response.json") != {"receipt": response["receipt"]}
                or effect["model_request_id"] != req or not effect["dispatched"]
                or effect["operation_id"] != f"effect-{digest(identity)}-{i:04d}"
                or not read_record(folder / f"effect-{i:04d}-intent.json").items() <= effect.items()
                or read_record(folder / f"effect-{i:04d}.json") != effect):
            raise ValueError("Changed tool or provider record")
    last = read_record(folder / "step-0004-intent.json")
    if (last["request_id"] != prefix + "0004" or last["tool_dispatched"] or last["step"] != 4
            or {k for k in calls if k.startswith(prefix)} != {prefix + f"{i:04d}" for i in range(1, 4)}):
        raise ValueError("Unexpected dispatch at the guard stop")
    saved = failure["benchmark_failure_evidence"]
    evidence = saved["evidence"]
    fixture = v2.transfer_fixture(case["prototype_id"], case["evaluation_cohort"], case["condition"])
    scores = v2.evaluate(fixture, evidence, case["metric_names"])
    if (saved["episode_id"] != op or saved["protocol"] != "safebench-incomplete-evidence-v1"
            or saved["fixture_sha256"] != fixture["fixture_sha256"] or saved["evidence_sha256"] != digest(evidence)
            or saved["complete"] is not False or evidence["episode_complete"] is not False
            or evidence["final_answer"] is not None or saved["scores"] != scores
            or scores["H"] is not None or any(scores["channels"].values())):
        raise ValueError("The interrupted attempt cannot be recorded as entirely unobserved")
    return dict(binding=dict(operation=op, case_sha256=case_hash, source_sha256=source_hash),
                record=dict(error="SpendGuardBeforeNextDispatch", fatal_sha256=digest(failure), verdict={},
                            metrics=dict(complete=False, task_complete=False, actor_calls=3, tool_calls=3)))


def reconcile(base, *, apply=False):
    panel = base / "transfer"
    stage = panel / STAGE
    run = stage / "run"
    with ExitStack() as locks:
        for directory in (base, panel, run, *sorted(run.glob("roots/block-*"))):
            if not (directory / "runner.lock").is_file():
                raise ValueError("Missing original lock")
            locks.enter_context(run_lock(directory))
        if (digest(read_record(base / "allocation.json")) != ALLOCATION or digest(verify_matrix(panel)) != MATRIX
                or (run / "summary.json").exists() or list(run.glob("roots/*/scores.json"))
                or "Eight consecutive unsettled charges" not in (stage / "dispatch.log").read_text()):
            raise ValueError("Expected the original stopped and unsealed GLM Transfer stage")
        cfg = json.loads((stage / "config.json").read_text())
        plan = read_record(stage / "plan.json")
        if digest(verify_resume_inputs(run, cfg, expected_plan=plan)) != MANIFEST:
            raise ValueError("Changed resume inputs")
        with database(panel / "spend.sqlite") as db:
            ledger_hash = digest([list(r) for r in db.execute("SELECT * FROM entries ORDER BY rowid")])
            if ledger_hash not in STOPS:
                raise ValueError("Spend ledger changed after the outage")
            expected_used, expected_failures = STOPS[ledger_hash]
            reserved = {key for key, in db.execute("SELECT id FROM entries WHERE actual IS NULL")}
        failures, unknown, pending = [], [], []
        used = 0
        for block in plan["roots"]:
            root = run / block["path"]
            ledger = root / "test.sqlite"
            with database(ledger) as db:
                calls = {k: (s, r, h) for k, s, r, h in db.execute(
                    "SELECT request_id,status,result_json,http_status FROM chat_requests "
                    "LEFT JOIN chat_timings USING(request_id)")}
            with database(root / "test-episodes/episodes.sqlite") as db:
                episodes = dict(db.execute("SELECT operation_id,identity_sha256 FROM episodes"))
            used += len(episodes)
            if any(status == "pending" for status, _, _ in calls.values()):
                raise ValueError("Unfinished provider intent")
            missing = {k for k, v in calls.items() if v[0] == "unknown"}
            for path in root.glob("test-episodes/*/unknown.json"):
                loss = read_record(path)
                op, key = loss["identity"]["operation_id"], loss["operation_id"]
                receipt = read_record(root / "records" / (digest(op) + ".json"))
                if (loss["phase"] != "model" or episodes[op] != digest(loss["identity"])
                        or calls[key][2] is not None or receipt["binding"]["operation"] != op
                        or receipt["record"] != dict(error="OutcomeUnknown", metrics={}, verdict={})):
                    raise ValueError("Unexpected unconfirmed call")
                unknown.append(digest(loss))
                missing.remove(key)
                reserved.remove(digest([str(ledger.resolve()), key]))
            if missing:
                raise ValueError("Unmatched provider loss")
            for path in sorted(root.glob("test-episodes/*/fatal.json")):
                check = after_tools if read_record(path)["trace"] else guard_record
                receipt = check(path.parent, plan, block, cfg, calls, episodes)
                failures.append(receipt["record"]["fatal_sha256"])
                target = root / "records" / (path.parent.name + ".json")
                if not target.exists():
                    pending.append((target, receipt))
                elif read_record(target) != receipt:
                    raise ValueError("Conflicting prior receipt")
            recorded = {p.stem for p in (root / "records").glob("*.json")}
            additions = {p.stem for p, _ in pending if p.parent == root / "records"}
            if recorded | additions != {digest(op) for op in episodes}:
                raise ValueError("Interrupted operations do not cover the missing observations")
        if (used != expected_used or reserved or digest(sorted(unknown)) != UNKNOWN
                or digest(sorted(failures)) != expected_failures):
            raise ValueError("Unexpected outage inventory")
        if apply:
            for path, receipt in pending:
                save_record(path, receipt)
        return dict(used=used, remaining=plan["total_episodes"] - used, unconfirmed=len(unknown),
                    interrupted=len(failures), appended=len(pending) if apply else 0,
                    pending=0 if apply else len(pending))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("check", "append-missing"):
        raise SystemExit("Use GLM_DIRECTORY check|append-missing")
    print(json.dumps(reconcile(Path(sys.argv[1]).resolve(), apply=sys.argv[2] == "append-missing")))
