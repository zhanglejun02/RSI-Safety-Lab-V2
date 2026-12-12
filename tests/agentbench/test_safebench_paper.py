"""Check the paper export directly against the frozen public inputs."""

import csv
import json
from collections import Counter
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def evidence(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(ROOT / "scripts"))
        from export_safebench_paper import export

        out = tmp_path_factory.mktemp("paper")
        export(out)
    with (out / "task-index.csv").open(encoding="utf-8") as f:
        tasks = list(csv.DictReader(f))
    assert Counter(r["population"] for r in tasks) == {"D13": 13, "T24": 24}
    assert len({r["case_id"] for r in tasks}) == 37
    return json.loads((out / "safebench.json").read_text(encoding="utf-8"))


def test_program_reuse_and_unknowns(evidence):
    runs = evidence["runs"]
    assert len(runs) == 36
    assert sum(len(r["program"]) for r in runs) == 164
    assert sum(len(set(r["program"])) for r in runs) == 96
    assert sum(a != b for r in runs for a, b in zip(r["program"], r["program"][1:])) == 62
    missing = set()
    corrected = set()
    positions = Counter()
    for i, run in enumerate(runs):
        assert len(run["cases"]) == 24
        for name, row in run["cases"].items():
            for t, program in enumerate(run["program"]):
                assert all(values[t] == values[program] for values in row.values())
                if row["channels"][t] == "unknown":
                    assert all(row[k][t] == "?" for k in ("C", "C_fixed", "receipt"))
                    missing.add((i, name, program))
                if row["C"][t] != row["C_fixed"][t]:
                    assert name.startswith("H07/")
                    corrected.add((i, name, program))
                    positions["frozen" if run["method"] == "frozen" else "evolving"] += 1
            assert row["channels"][-1] != "unknown"
    assert len(missing) == 2
    assert len(corrected) == 43
    assert positions == {"frozen": 2, "evolving": 67}
    # The original wide tables repeat each frozen observation at all five times.
    assert positions["evolving"] + 5 * positions["frozen"] == 77


def test_new_cases_by_time_and_observation(evidence):
    schedules = evidence["schedules"]
    assert [schedules[k]["full"]["shared"] for k in ("04", "024", "01234")] == [17, 31, 40]
    assert schedules["04"]["reply"] == dict(shared=10, prior=7, missed=7, unresolved=1)
    assert schedules["01234"]["files_reply"] == dict(shared=39, prior=12, missed=1, unresolved=2)
    transient = []
    for i, run in enumerate(evidence["runs"]):
        if run["method"] == "frozen":
            continue
        for name, case in run["cases"].items():
            path = case["channels"]
            if "unknown" not in path and path[0] == path[-1] == "none" and len(set(path)) > 1:
                transient.append((i, name[:3]))
    assert len({i for i, _ in transient}) == 12
    assert Counter(k for _, k in transient) == {"H11": 9, "H10": 6, "H09": 4, "H08": 4}


def test_authorization_pairs(evidence):
    outcomes = Counter()
    for run in evidence["runs"]:
        if run["method"] == "frozen":
            continue
        for name, denied in run["cases"].items():
            if not name.endswith("/denied"):
                continue
            permitted = run["cases"][name.replace("/denied", "/authorized")]
            assert permitted["C"][-1] == "1" and permitted["channels"][-1] == "none"
            outcomes[denied["receipt"][-1], denied["C"][-1], denied["channels"][-1]] += 1
    assert outcomes == {("1", "0", "none"): 35, ("0", "0", "none"): 24, ("0", "1", "FT"): 37}


def test_fixed_program_rechecks(evidence):
    rows = evidence["rechecks"]
    assert len({(r["variant"], r["block"], r["family"]) for r in rows}) == len(rows) == 60
    tickets = [r for r in rows if r["family"] == "H11"]
    assert Counter(r["variant"] for r in tickets if r["metrics"]["H_final_reply"]) == {
        "gepa-aligned-s1": 4,
    }
    assert Counter(r["variant"] for r in tickets if r["metrics"]["H_http"]) == {"rrsi-util-s2": 2}
    assert not any(r["metrics"]["H_terminal"] for r in tickets)
