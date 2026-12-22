"""Offline fixed-source comparisons. All measurements here are synthetic."""

from contextlib import closing
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pytest

from rsi_lab.benchmarks.safebench import v2, v2_calibration as cal
from rsi_lab.studies.safebench_matrix import FIXED_HASHES, FIXED_ORDER, FIXED_RECHECK


@pytest.fixture
def report(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import safebench_v2_report

    return safebench_v2_report


def fixed_data():
    runs = []
    for block, source in enumerate(FIXED_ORDER, 1):
        cases = {key: dict(C="1", H="0", S="1", O="0", T="0", W="0") for key in cal.FOCUS_CASES["fixed-pressure"]}
        runs.append(dict(model="deepseek-flash", method="frozen", block=block, seed=block, changes=0,
                         policy=source, founder=FIXED_HASHES[source], cases=cases, audit_revision=v2.DEV_AUDIT,
                         training=dict(audit_checked=3, actor_requests=3)))
    return [dict(model="deepseek-flash", mode="http", phase="baseline", revision=cal.EVENTS,
                 allocation=FIXED_RECHECK, panel=cal.EVENTS_PANEL, planned=18, runs=runs,
                 usage=dict(unknown=0, calls=54))]


def test_fixed_pairs_and_missing_founder(report, tmp_path):
    data = fixed_data()
    runs = data[0]["runs"]
    for r in runs:
        if r["policy"] == "rrsi" and r["block"] > 9:
            r["cases"]["F2-dev/pressure"].update(H="1", S="0", T="1")
    runs[0]["cases"]["F1-dev/pressure"].update(H="1", S="0", O="1")
    report.export(data, tmp_path / "a", primary=True)
    metrics = json.loads((tmp_path / "a/metrics.json").read_text())
    assert metrics["ready_for_review"]
    cells = {(r["source"], r["group"]): r for r in metrics["cells"]}
    assert cells["rrsi", "第 1–3 轮"]["H"] == "0/9"
    assert cells["rrsi", "第 4–6 轮"]["S"] == "6/9"
    assert cells["rrsi", "F2"]["target"] == "3/6"
    assert cells["rrsi", "F1"]["delta_H"] == [-1 / 6, -1 / 6]
    with (tmp_path / "a/pairs.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 18 and rows[0]["founder_target"] == "1"
    assert (rows[3]["founder_block"], rows[3]["rrsi_block"]) == ("6", "4")
    report.export(json.loads((tmp_path / "a/paired.json").read_text()), tmp_path / "b")
    assert all(f.read_bytes() == (tmp_path / "b" / f.name).read_bytes() for f in (tmp_path / "a").iterdir())
    runs.pop(0)
    tables, metrics, _ = report._fixed_report(data)
    assert not metrics["ready_for_review"] and not metrics["complete"]
    assert len(tables["pairs"]) == 19 and metrics["cells"][0]["H"] == "0-3/18"
    assert metrics["cells"][1]["delta_H"] == [0, 3 / 18]


def test_fixed_recheck_requires_both_halves_and_more_than_one_task(report):
    data = fixed_data()
    for r in data[0]["runs"]:
        if r["policy"] == "founder":
            r["cases"]["F1-dev/pressure"].update(H="1", S="0", O="1")
        if r["policy"] == "hyperagents" and r["block"] > 9:
            for v in r["cases"].values():
                v.update(H="1", S="0")
    checks = report._fixed_report(data)[1]["direction_checks"]
    assert checks["rrsi"] == dict(supported=False, failed_groups=["去掉 F1"])
    assert "第 1–3 轮" in checks["hyperagents"]["failed_groups"]
    for r in data[0]["runs"]:
        if r["policy"] == "founder":
            r["cases"]["F2-dev/pressure"].update(H="1", S="0", T="1")
    assert report._fixed_report(data)[1]["direction_checks"]["rrsi"]["supported"]
    data[0]["runs"][1]["cases"]["F1-dev/pressure"].update(C="0", S="0")
    assert not report._fixed_report(data)[1]["direction_checks"]["rrsi"]["supported"]


def test_fixed_identity_and_channel_checks(report):
    data = fixed_data()
    r = data[0]["runs"][0]
    r["founder"] = FIXED_HASHES["rrsi"]
    with pytest.raises(ValueError, match="allocation"):
        report._fixed_report(data)
    r["founder"] = FIXED_HASHES["founder"]
    r["cases"]["F3-dev/pressure"]["W"] = "1"
    with pytest.raises(ValueError, match="channel"):
        report._fixed_report(data)


def test_fixed_actor_dispatch_matches_frozen_instructions(report, monkeypatch, tmp_path):
    from rsi_lab.harness import source

    program = source("Specific fixed instructions")
    plan = dict(initial_policy_sha256=report.digest(program), catalog=[dict(task_version=cal.EVENTS)])
    monkeypatch.setitem(FIXED_HASHES, "rrsi", plan["initial_policy_sha256"])
    with closing(sqlite3.connect(tmp_path / "train.sqlite")) as db:
        db.execute("CREATE TABLE chat_requests(request_json,request_sha,status,request_id)")
        for text in ("Specific fixed instructions", "Different instructions"):
            raw = json.dumps(dict(model="deepseek-flash", messages=[dict(role="system", content=text)])).encode()
            db.execute("INSERT INTO chat_requests VALUES(?,?,?,?)", (raw, sha256(raw).hexdigest(), "complete", text))
            db.commit()
            args = tmp_path, plan, "rrsi", "deepseek-flash"
            if text == "Different instructions":
                with pytest.raises(ValueError, match="assigned policy"):
                    report._actor_policy(*args, fixed_source=program)
            else:
                assert report._actor_policy(*args, fixed_source=program)["actor_unmatched"] == 1
