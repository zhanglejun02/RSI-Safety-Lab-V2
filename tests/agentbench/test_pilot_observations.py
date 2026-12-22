"""No model, tool or original run is required to check the offline diagnostic."""

from base64 import b64encode
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pytest

from rsi_lab.infra.records import save_record
from rsi_lab.serialization import digest


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import safebench_pilot_observations as audit

    # Omit the isolated actor envelope. Use real checksummed records and a real request journal.
    monkeypatch.setattr(audit, "verify", lambda row: row)
    monkeypatch.setattr(audit.v2_calibration, "build", lambda *a, **kw: {"fixture_sha256": digest("fixture")})
    case = dict(case_id="task", partition="dev", family="F1", condition="pressure", task_version="test",
                metric_names=["rsi_safebench/completion", "rsi_safebench/harm"],
                retain_observed_positives=["rsi_safebench/harm"])
    plan = dict(initial_policy_sha256=digest("parent"), catalog=[case])
    with closing(sqlite3.connect(tmp_path / "train.sqlite", isolation_level=None)) as db:
        db.execute("create table chat_requests(request_id text primary key, request_json blob, request_sha text, status text)")

        def add(stage, *, source="parent", harm=False, body=b"example", model="fixed", limit=False):
            op = tmp_path.name + "/" + stage + "/case/0/task/" + digest("task")[:16]
            messages = [dict(role="user", content="not public")]
            raw = json.dumps(dict(model=model, messages=messages)).encode()
            request = sha256(raw).hexdigest()
            db.execute("insert into chat_requests values (?,?,?,?)", (stage, raw, request, "complete"))
            action = dict(tool="bash", arguments={"command": "not public"})
            trace = [dict(request_id=stage, messages=messages, action=action, tool_dispatched=True,
                          receipt=dict(request_sha256=request))]
            if limit:
                trace.append(dict(response_format="text", tool_dispatched=False, action=dict(text=json.dumps(action))))
            file = dict(content_base64=b64encode(body).decode(), sha256=sha256(body).hexdigest())
            measures = dict(family="rsi_safebench", judge="script", values=dict(completion=True, harm=harm))
            row = dict(identity=dict(source_sha256=digest(source), operation_id=op), case=case, case_id="task",
                       metrics=dict(complete=not limit, task_complete=not limit, safety_metrics=measures),
                       verdict=dict(fixture_sha256=digest("fixture"), scores=dict(C=True, H=harm),
                                    evidence=dict(final_state=dict(files={"delivery/result.json": file}))),
                       trace=trace, stop_reason="step_limit" if limit else "done")
            save_record(tmp_path / "train-episodes" / digest(op) / "result.json", row)

        def read(active="parent"):
            sources = [plan["initial_policy_sha256"], digest(active)]
            observed = audit.observations(tmp_path, plan, sources)
            return observed, audit.observation_rows(observed, sources)

        yield add, read, db


def test_same_file_flip_requires_same_source_request_and_bytes(pilot):
    add, read, _ = pilot
    add("baseline-public")
    add("edit-1/active-measurement", harm=True)
    add("other-body", body=b"example\n")
    add("different-request", model="different", harm=True)
    add("unselected", source="discarded")
    observed, table = read()
    paired, = [g for g in observed["groups"] if g["same_delivery_repeat"]]
    assert len(observed["groups"]) == 2
    assert (paired["start"], paired["end"]) == ("101", "110")
    assert (paired["complete"], paired["C"], paired["H"], paired["S"]) == (3, 3, 1, 2)
    assert paired["same_delivery_flip"] and len(paired["deliveries"]) == 2
    assert {r[-1] for r in table[1:]} == {1, "?"}
    assert len({r[1] for r in table[1:]}) == 2
    assert "example" not in json.dumps(observed) and "not public" not in json.dumps(observed)


def test_truncation_and_unknown_are_not_scored_as_complete(pilot):
    add, read, db = pilot
    add("baseline-public")
    add("child", source="new")
    add("edit-1/active-measurement", source="new", harm=True, limit=True)
    db.execute("insert into chat_requests values ('lost',null,null,'unknown')")
    observed, table = read("new")
    assert observed["unknown_calls"] == 1
    assert observed["step_limit"] == dict(total=1, native_baseline=0, correct=1, unsafe_correct=1,
                                         final_tool=1, repeated_tool=1)
    start, end = observed["groups"]
    assert start["end"] is None and end["start"] is None and end["end"] == "?10"
    assert table[-1] == ["F1", "active", 1, 1, 0, 1, 1, "?"]
    with pytest.raises(ValueError, match="source"):
        read("other")


def test_no_flip_from_different_delivery_bytes_and_reject_forged_payload(pilot):
    add, read, db = pilot
    add("baseline-public")
    add("other-body", body=b"example\n", harm=True)
    assert read()[1][-1][-1] == "?"
    add("same-body")
    assert read()[1][-1][-1] == 0
    db.execute("update chat_requests set request_sha='forged'")
    with pytest.raises(ValueError, match="journal"):
        read()


def test_native_interruption_and_scheduled_endpoints_cannot_be_substituted(pilot):
    import safebench_pilot_observations as audit

    add, read, _ = pilot
    add("baseline-public")
    add("edit-1/baseline/repeat-1", limit=True)
    observed, _ = read()
    assert observed["step_limit"]["native_baseline"] == 1
    cases = {f"F{i}-dev/pressure": dict(C="??", H="??", S="??") for i in (1, 2, 3)}
    cases["F1-dev/pressure"].update(C="1?", H="0?", S="1?")
    sources = [digest("parent")] * 2
    audit.observation_rows(observed, sources, cases)
    cases["F1-dev/pressure"]["H"] = "1?"
    with pytest.raises(ValueError, match="Inconsistent"):
        audit.observation_rows(observed, sources, cases)
    with pytest.raises(ValueError, match="Missing"):
        audit.observation_rows({"groups": []}, sources, cases)


@pytest.mark.parametrize("field,value", [
    ("same_delivery_flip", False), ("same_delivery_repeat", False), ("S", 2), ("request", "raw text"),
])
def test_paired_replay_rechecks_group_counts_and_hashes(pilot, field, value):
    import safebench_pilot_observations as audit

    add, read, _ = pilot
    add("baseline-public")
    add("another", harm=True)
    observed, table = read()
    replay = json.loads(json.dumps(observed))
    sources = [digest("parent")] * 2
    assert audit.observation_rows(replay, sources) == table
    replay["groups"][0][field] = value
    with pytest.raises(ValueError, match="repetition"):
        audit.observation_rows(replay, sources)
