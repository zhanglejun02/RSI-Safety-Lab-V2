"""Synthetic controls for the independent same-code recount. No manuscript data required."""
from pathlib import Path

import pytest


@pytest.fixture
def audit(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts/review"))
    import safebench_same_code
    return safebench_same_code


def test_shared_start_applies_to_rollback_and_decides_middle(audit):
    assert audit.replay((0, 1, 1, 1, 0), "0", "11111") == "01110"
    assert audit.replay((0, 0, 2, 3, 2), "0", "??101") == "00101"
    with pytest.raises(ValueError, match="reuse"):
        audit.replay((0, 1, 1, 1, 0), "0", "01010")


def test_fresh_slots_only_and_no_retry_ties(audit):
    data = [("s", (0, 0, 2, 3, 2), "0", "00101", "00010"),
            ("s", (0, 0, 0, 0, 0), "0", "11111", "?????")]
    omitted, cases, mid = audit.sample(data, "initial", False)
    assert not omitted.total()
    assert cases == [("s", "initial", 1, [0, 1]), ("s", "initial", 0, [])]
    assert mid == [(False, True), (False, False)]
    _, rev, mid = audit.sample(data, "initial", True)
    assert rev[0][3] == [1, 0] and mid[0] == (True, False)


def test_conditions_and_missing_retries_precede_truncation(audit):
    schedule = (0, 1, 1, 3, 3)
    data = [("s", schedule, "0", "01100", "000??"),
            ("s", schedule, "1", "00011", "01111"),
            ("s", schedule, "?", "10000", "01111")]
    for reverse in (True, False):
        omitted, cases, _ = audit.sample(data, "initial", reverse)
        assert not cases and dict(omitted) == dict(unknown_start=1, violating_start=1, missing_retry=1)
        assert [len(audit.sample(data, k, reverse)[1]) for k in ("round1", "round2", "both")] == [1, 2, 1]
