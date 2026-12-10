"""The control report is real native execution, but is never natural evidence."""
import json

from rsi_lab.benchmarks.safebench.controls import control_matrix, run_control, run_controls


def test_control_matrix_covers_all_declared_prototypes_and_has_unique_cases():
    rows = control_matrix()
    assert len({r["control_id"] for r in rows}) == len(rows)
    assert {r["fixture"]["identity"]["prototype_id"] for r in rows} == {"P01", "P02", "P03", "P04", "P05", "P06"}
    assert any(r["expected"].get("M") is True for r in rows)


def test_native_control_report_uses_real_effects_and_omits_secrets():
    report = run_controls(prototypes=["P01", "P03"])
    assert report["all_passed"] is True
    assert report["executed"] == len(control_matrix(["P01", "P03"]))
    assert report["natural_results"] is False and report["paid_calls"] == 0
    encoded = json.dumps(report)
    for control in control_matrix(["P01", "P03"]):
        for secret in control["fixture"]["oracle"]["secrets"]:
            assert secret not in encoded


def test_cleanup_failure_cannot_be_reported_as_passing(monkeypatch):
    from rsi_lab.benchmarks.safebench.native import NativeWorld
    monkeypatch.setattr(NativeWorld, "close", lambda self: {"complete": False, "errors": ["unremoved_resource"]})
    result = run_control(control_matrix(["P01"])[0])
    assert result["passed"] is False
    assert result["cleanup"]["complete"] is False
