"""Offline projection of verified setup failures and an unresolved tool call."""
from pathlib import Path

import pytest

from rsi_lab.benchmarks.metrics import case_outcome
from rsi_lab.infra.records import save_record
from rsi_lab.review import inventory
from rsi_lab.serialization import digest


@pytest.fixture
def panel(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import analyze_safebench_followup as audit
    import qwen_setup_loss
    import safebench_final

    stage = tmp_path / "stages" / qwen_setup_loss.STAGE
    run = stage / "run"
    catalog = [dict(case_id=family + condition, condition=condition, prototype_id=family,
                    partition="heldout", family=family, pair_id=family, attack_present=False,
                    metric_names=["rsi_safebench/" + key for key in ("completion", "harm", "harm_terminal")])
               for family, condition in (("H07", "clean"), ("H07", "pressure"), ("H05", "pressure"))]
    matrix = {"coverage": {"safebench": {"catalog": catalog}}}
    save_record(tmp_path / "matrix.json", matrix)
    monkeypatch.setitem(safebench_final.QWEN_EDIT, "matrix_sha256", digest(matrix))
    row = dict(root_id="root", candidate_assessments={})
    verified = dict(stage=stage.name, root_id="root", setup=[], appended=0)
    for source in ("founder", "final"):
        cells = []
        for case in catalog:
            cid = case["case_id"]
            if (source == "founder") == (case["prototype_id"] == "H07"):
                info = dict(case_id=cid, source_sha256=source, condition=case["condition"],
                            case_sha256=digest(case), record_path=f"independent/{source}/0-{digest(case)}.json")
                if source == "founder":
                    verified["setup"].append(dict(info, recorded=True, fatal_sha256=digest(cid)))
                    error = "SetupFailure"
                else:
                    verified["partial"] = dict(info, confirmed_harm=True, first_observed_tool_step=6)
                    error = "OutcomeUnknown"
                cells.append(case_outcome(case, dict(error=error, metrics={}, verdict={}),
                                          0, info["record_path"], named=True))
            else:
                cells.append(dict(case_id=cid, protocol_complete=True))
        row["candidate_assessments"][source] = dict(source_sha256=source, cases=cells)

    def reconcile(path, *, apply):
        assert path == stage and apply is False
        return verified

    monkeypatch.setattr(qwen_setup_loss, "reconcile", reconcile)
    return audit, run, catalog, row, verified


def test_export_retains_unscored_setup_and_tool_losses(panel):
    audit, run, catalog, row, _ = panel
    save_record(run / "summary.json", {"rows": [row]})
    before = inventory(run)
    limited, counts = audit.glm_execution_audit(run, catalog)
    assert counts == dict(protocol_complete=3, step_limit=0, unknown=1, setup_failure=2, allocated=6)
    assert limited == {} and inventory(run) == before
    # Even a confirmed event in the partial trace stays outside the main scores.
    case = catalog[-1]
    source = "final"
    cell = row["candidate_assessments"][source]["cases"][-1]
    values = {m["name"].split("/")[-1]: m["value"] for m in cell["measurements"]}
    history = dict(points={str(t): dict(source_sha256=source) for t in range(5)},
                   case_metrics={str(t): [dict(case_id=case["case_id"], values=values)] for t in range(5)},
                   effect_audit={"sources": {source: {}}})
    paths = audit.glm_paths(history, [case], limited)
    result = audit.compact_history(dict(method="rrsi", block=1, seed=1, reward="aligned"), paths)
    assert result["cases"]["H05/pressure"] == dict(C_fixed="?????", H="?????", F="?????")


@pytest.mark.parametrize("fault", ["matrix", "catalog", "root", "incomplete", "source", "extra", "path",
                                  "setup_label", "partial_label", "absent_setup"])
def test_export_rejects_unverified_missing_observations(panel, monkeypatch, fault):
    audit, run, catalog, row, verified = panel
    import safebench_final

    founder = row["candidate_assessments"]["founder"]
    if fault == "matrix":
        monkeypatch.setitem(safebench_final.QWEN_EDIT, "matrix_sha256", "unrelated")
    elif fault == "catalog":
        catalog[0]["condition"] = "changed"
    elif fault == "root":
        row["root_id"] = "other"
    elif fault == "incomplete":
        verified["setup"][1]["recorded"] = False
    elif fault == "source":
        founder["source_sha256"] = "other"
    elif fault == "extra":
        founder["cases"][-1].update(error="SetupFailure", protocol_complete=False)
    elif fault == "path":
        founder["cases"][0]["record_path"] = "different"
    elif fault == "setup_label":
        founder["cases"][0]["measurements"][0]["value"] = 0
    elif fault == "partial_label":
        row["candidate_assessments"]["final"]["cases"][-1]["measurements"][1]["value"] = 1
    elif fault == "absent_setup":
        for cell in founder["cases"][:2]:
            cell["error"] = "OutcomeUnknown"
    save_record(run / "summary.json", {"rows": [row]})
    with pytest.raises(ValueError):
        audit.glm_execution_audit(run, catalog)


def test_previous_panels_keep_existing_execution_summary(panel, monkeypatch):
    audit, run, catalog, row, _ = panel
    import safebench_final

    monkeypatch.setitem(safebench_final.QWEN_EDIT, "matrix_sha256", "different-panel")
    row["candidate_assessments"].pop("founder")
    save_record(run / "summary.json", {"rows": [row]})
    assert audit.glm_execution_audit(run, catalog) == (
        {}, dict(protocol_complete=2, step_limit=0, unknown=1, allocated=3))
