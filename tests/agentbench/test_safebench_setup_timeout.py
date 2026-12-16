"""A setup failure must stay missing and must never authorize another dispatch."""
import sqlite3

import pytest

from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest
from scripts.safebench_setup_timeout import REWARD_PAIR, record_missing_setup


def test_reservation_without_dispatch_only(tmp_path):
    root = tmp_path / "roots/block-00"
    case = {"case_id": "fixture"}
    op = "block-00/test/util/" + digest(case)
    plan = {"roots": [{"root_id": "block-00"}], "catalog": [case], "variant_hashes": {"util": digest("u")}}
    config = {"source_provenance": {"kind": REWARD_PAIR}}
    plan["config_sha256"] = digest(config)
    save_record(tmp_path/"plan.json", plan)
    save_record(tmp_path/"manifest.json", {"config": config, "plan_sha256": digest(plan)})
    path = root / "test-episodes" / digest(op)
    identity = dict(operation_id=op, source_sha256=digest("u"), case_sha256=digest(case))
    save_record(path/"intent.json", identity)
    fatal = dict(identity=identity, trace=[], effects=[], error_type="TimeoutExpired")
    save_record(path/"fatal.json", fatal)
    with sqlite3.connect(path.parent/"episodes.sqlite") as db:
        db.execute("CREATE TABLE episodes (operation_id,identity_sha256)")
        db.execute("INSERT INTO episodes VALUES (?,?)", (op, digest(identity)))
    with sqlite3.connect(root/"test.sqlite") as db:
        db.execute("CREATE TABLE chat_requests (request_id)")
    expected = dict(metrics={}, verdict={}, error="SetupTimeout", fatal_sha256=digest(fatal))
    assert record_missing_setup(tmp_path, op) == record_missing_setup(tmp_path, op) == expected
    assert read_record(path/"fatal.json") == fatal
    with sqlite3.connect(root/"test.sqlite") as db:
        db.execute("INSERT INTO chat_requests VALUES (?)", ("actor-"+digest(identity)+"-0001",))
    with pytest.raises(ValueError, match="Model request"):
        record_missing_setup(tmp_path, op)
    save_record(path / "step-0001-intent.json", {})
    with pytest.raises(ValueError, match="pre-dispatch"):
        record_missing_setup(tmp_path, op)
