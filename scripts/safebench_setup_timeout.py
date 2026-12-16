"""Reconcile a reserved, never-dispatched replay slot without retrying it."""
from contextlib import closing
import sqlite3

from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.serialization import digest
from rsi_lab.studies.update_confirmation import REWARD_PAIR


def verify_setup_timeout(directory, root_id, binding):
    """Require independent journal and ledger evidence before accepting a missing slot."""
    root = directory / "roots" / root_id
    op = binding["operation"]
    path = root / "test-episodes" / digest(op)
    identity = read_record(path / "intent.json")
    fatal = read_record(path / "fatal.json")
    if ({p.name for p in path.iterdir()} != {"intent.json", "fatal.json"}
            or fatal != dict(identity=identity, trace=[], effects=[], error_type="TimeoutExpired")
            or identity["operation_id"] != op or not op.startswith(root_id + "/test/")
            or any(identity[k] != binding[k] for k in ("source_sha256", "case_sha256"))):
        raise ValueError("Not an isolated pre-dispatch timeout")

    def query(db, sql, arg):
        with closing(sqlite3.connect((root / db).resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            return conn.execute(sql, (arg,)).fetchall()

    key = digest(identity)
    if query("test-episodes/episodes.sqlite", "SELECT identity_sha256 FROM episodes WHERE operation_id=?", op) != [(key,)]:
        raise ValueError("Episode reservation does not match the failed setup")
    if query("test.sqlite", "SELECT 1 FROM chat_requests WHERE request_id GLOB ?", "actor-" + key + "-*"):
        raise ValueError("Model request found for a supposedly unstarted slot")
    return {"error": "SetupTimeout", "metrics": {}, "verdict": {}, "fatal_sha256": digest(fatal)}


def record_missing_setup(directory, operation):
    """Explicit operator action on a stopped reward pair. Append only a non-scoring receipt."""
    with run_lock(directory):
        plan = read_record(directory / "plan.json")
        manifest = read_record(directory / "manifest.json")
        config = manifest["config"]
        root_id, phase, variant, case = operation.split("/")
        if ((directory / "summary.json").exists() or phase != "test"
                or config["source_provenance"]["kind"] != REWARD_PAIR
                or manifest["plan_sha256"] != digest(plan) or plan["config_sha256"] != digest(config)
                or root_id not in {r["root_id"] for r in plan["roots"]}
                or case not in {digest(c) for c in plan["catalog"]}):
            raise ValueError("Expected an unfinished allocated reward-pair slot")
        root = directory / "roots" / root_id
        with run_lock(root):
            if (root / "scores.json").exists():
                raise ValueError("Completed block")
            binding = dict(operation=operation, source_sha256=plan["variant_hashes"][variant], case_sha256=case)
            record = verify_setup_timeout(directory, root_id, binding)
            save_record(root / "records" / (digest(operation) + ".json"), dict(binding=binding, record=record))
            return record
