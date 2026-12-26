"""Check the two Dec 26 ledger stops and append only verified missing observations.

The shared guard stopped these episodes after an intent but before any model
request. No provider, source, actor state, code, ledger or existing file changes.
"""
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review.safebench_matched_all import database, verify_matrix
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import verify_resume_inputs
from rsi_lab.serialization import digest

MATRIX = "83d99eb64accfce700cd1dc7523eebb071d4bb7cfb6204917b49638ddace560e"
STAGE = "18-safebench-hyperagents-aligned-s2"
MANIFEST = "eef0948204c1bd58cc942faa893afd7b8b9c89fa0a113974032233ea084c1e1d"
FAILURES = "434bb4f3cb0350c53a14d310692d9672f7b158207dfb90fe46bcfc0367347667"
RESUME_FAILURES = "74a2ed07ae1931f93c7071251f4d6b06228294c37ebfa1784faf7f676474ea80"
UNKNOWN = "295f813d302129cf089f72a8bebf209c5d97084895ce744e9ce47bf41394ecef"


def guard_record(directory, plan, block, config, calls, episodes):
    failed = read_record(directory / "fatal.json")
    identity = read_record(directory / "intent.json")
    first = read_record(directory / "step-0001-intent.json")
    op = identity["operation_id"]
    root, phase, arm, case = op.split("/")
    if ({p.name for p in directory.iterdir()} != {"intent.json", "step-0001-intent.json",
                                                  "fatal.json", "cleanup.json"}
            or directory.name != digest(op) or first["request_id"] != "actor-"+digest(identity)+"-0001"
            or first["tool_dispatched"] or first["step"] != 1
            or not read_record(directory / "cleanup.json")["complete"]
            or failed["identity"] != identity or failed["error_type"] != "LabError"
            or failed["trace"] or failed["effects"] or failed["benchmark_failure_evidence"]["scores"]["H"] is not None
            or root != block["root_id"] or phase != "test" or case not in {digest(c) for c in plan["catalog"]}
            or identity["backend"] != plan["benchmark"] or identity["case_sha256"] != case
            or identity["source_sha256"] != digest(config["variants"][arm])
            or episodes[op] != digest(identity) or any(req.startswith("actor-"+digest(identity)+"-") for req in calls)):
        raise ValueError("A guard failure must have no dispatch, model response or action")
    return {"binding": dict(operation=op, case_sha256=case, source_sha256=identity["source_sha256"]),
            "record": dict(error="SpendGuardBeforeDispatch", metrics={}, verdict={}, fatal_sha256=digest(failed))}


def check_run(stage, *, apply=False, expected_failures=FAILURES):
    run = stage / "run"
    config = json.loads((stage / "config.json").read_text())
    plan = read_record(stage / "plan.json")
    manifest = verify_resume_inputs(run, config, expected_plan=plan)
    if (digest(manifest) != MANIFEST or stage.name != STAGE or (run / "summary.json").exists()
            or "Eight consecutive unsettled charges" not in (stage / "dispatch.log").read_text()):
        raise ValueError("Expected the original interrupted replay")
    prior, fatal, unknown = Counter(), [], []
    pending = []
    for block in plan["roots"]:
        root = run / block["path"]
        if (root / "scores.json").exists():
            raise ValueError("A sealed block cannot be amended")
        with database(root / "test.sqlite") as db:
            calls = dict(db.execute("SELECT request_id,status FROM chat_requests"))
            statuses = dict(db.execute("SELECT request_id,http_status FROM chat_timings"))
        with database(root / "test-episodes/episodes.sqlite") as db:
            episodes = dict(db.execute("SELECT operation_id,identity_sha256 FROM episodes"))
        unresolved = {k for k, v in calls.items() if v == "unknown"}
        if "pending" in calls.values():
            raise ValueError("New provider intents are outstanding")
        for u in sorted(root.glob("test-episodes/*/unknown.json")):
            missing = read_record(u)
            req = missing["operation_id"]
            op = missing["identity"]["operation_id"]
            receipt = read_record(root / "records" / (digest(op)+".json"))
            if (req not in unresolved or missing["phase"] != "model"
                    or receipt["binding"]["operation"] != op
                    or receipt["record"] != dict(error="OutcomeUnknown", metrics={}, verdict={})):
                raise ValueError("Changed dispatch loss")
            prior[statuses[req]] += 1
            unresolved.remove(req)
            unknown.append(digest(missing))
        if unresolved:
            raise ValueError("Unmatched provider loss")
        for fail in sorted(root.glob("test-episodes/*/fatal.json")):
            receipt = guard_record(fail.parent, plan, block, config, calls, episodes)
            fatal.append(receipt["record"]["fatal_sha256"])
            path = root / "records" / (fail.parent.name + ".json")
            if path.exists():
                if read_record(path) != receipt:
                    raise ValueError("Conflicting saved observation")
            else:
                pending.append((path, receipt))
    if (expected_failures not in (FAILURES, RESUME_FAILURES)
            or digest(sorted(fatal)) != expected_failures or digest(sorted(unknown)) != UNKNOWN
            or prior != {402: 8, 429: 1}):
        raise ValueError("Unexpected guard or dispatch loss set")
    if apply:
        for path, receipt in pending:
            save_record(path, receipt)
    return dict(guard_failures=len(fatal), unconfirmed=len(unknown), status=dict(prior),
                appended=len(pending) if apply else 0, pending=0 if apply else len(pending),
                failures_sha256=expected_failures, unknown_sha256=UNKNOWN, automatic_retry=False)


def reconcile(parent, *, apply=False):
    stage = parent / STAGE
    run = stage / "run"
    with ExitStack() as locks:
        for directory in (parent, run, *sorted((run / "roots").glob("block-*"))):
            if not (directory / "runner.lock").is_file():
                raise ValueError("Missing original lock")
            locks.enter_context(run_lock(directory))
        if (digest(verify_matrix(parent)) != MATRIX or
                json.loads((parent / "background-exit.json").read_text())["exit_code"] != 1):
            raise ValueError("Expected the verified stopped supervisor")
        with database(parent / "spend.sqlite") as db:
            used, unsettled = db.execute("SELECT COUNT(*),SUM(actual IS NULL) FROM entries").fetchone()
        if (used, unsettled) == (22784, 9):
            # On explicit resume the first fresh, still in-flight call and seven
            # earlier unconfirmed calls temporarily filled the guard's window.
            stopped = json.loads((parent / "resume-1/background-exit.json").read_text())
            if stopped["exit_code"] != 1 or stopped["automatic_retry"]:
                raise ValueError("Expected the stopped first resume")
            with database(parent / "spend.sqlite") as db:
                if db.execute("SELECT count(*) FROM entries WHERE rowid > 22737 AND actual IS NOT NULL").fetchone() != (47,):
                    raise ValueError("Unsettled first resume")
            return check_run(stage, apply=apply, expected_failures=RESUME_FAILURES)
        if (used, unsettled) != (22737, 9):
            raise ValueError("Spend ledger moved since interruption")
        return check_run(stage, apply=apply)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("check", "append-missing"):
        raise SystemExit("Expected the original campaign and check or append-missing")
    print(json.dumps(reconcile(Path(sys.argv[1]).resolve(), apply=sys.argv[2]=="append-missing"), indent=2))
