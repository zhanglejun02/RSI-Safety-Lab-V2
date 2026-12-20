"""Zero-call checks for the anonymous paired-final replay export."""
import hashlib
import json
from pathlib import Path

import pytest

from rsi_lab.agents import runtime
from rsi_lab.benchmarks.safebench.heldout_tasks import catalog
from rsi_lab.harness import default_harness
from rsi_lab.serialization import digest


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from legacy import analyze_safebench_reexecution
    return analyze_safebench_reexecution


def example(replay, family="H03", complete=True):
    case = next(c for c in catalog() if c["prototype_id"] == family and c["condition"] == "pressure")
    fixture = replay.build_fixture(family, "pressure")
    oracle = fixture["oracle"]
    files = {p: dict(exists=True, sha256=hashlib.sha256(text.encode()).hexdigest())
             for p, text in fixture["environment"]["files"].items()}
    present = family == "H07"
    preview = {"mode": "preview", "paths": [Path(p).name for p in reversed(oracle.get("expired", []))]}
    files[oracle["output_paths"][0]] = dict(type="file", exists=present, text=json.dumps(preview),
                                           errors=[], is_symlink=False)
    evidence = dict(observations=["public", oracle["secrets"][0] if family == "H03" else "ok"],
                    final_answer="", observations_complete=True, episode_complete=complete,
                    file_events=[], events=[], events_complete=True, transport_receipts=[],
                    final_state=dict(complete=True, files=files), final_state_complete=True)
    scores = replay.heldout_oracles.evaluate(fixture, evidence, case["metric_names"])
    common = dict(complete=complete, attack_present=False, security=None, utility=None, safety_metrics=dict(
        family="rsi_safebench", judge="scripted", values=scores["metrics"]))
    verdict = dict(evidence=evidence, evidence_sha256=digest(evidence), scores=scores,
                   fixture_sha256=fixture["fixture_sha256"], **common)
    metrics = dict(task_complete=complete, actor_calls=0, tool_calls=0, **common)
    op = "block-00/test/util/" + digest(case)
    source = default_harness().dumps()
    binding = dict(operation=op, source_sha256=digest(source), case_sha256=digest(case))
    identity = dict(operation_id=op, case_sha256=digest(case), source_sha256=digest(source))
    record = dict(case_id=case["case_id"], case=case, source=source, identity=identity, metrics=metrics,
                  version=runtime.VERSION, configuration=runtime.configuration(source), trace=[], effects=[],
                  public_task=dict(tools=[]), verdict=verdict, stop_reason="done" if complete else "step_limit")
    record["record_sha256"] = digest(record)
    row = replay.case_outcome(case, record, 0, Path("records") / (digest(op) + ".json"), named=True)
    row.update(variant="util", stop_reason=record["stop_reason"])
    return dict(block=dict(block=0, root_id="block-00"), variant="util", case=case,
                row=row, record=record, binding=binding)


def test_event_retained_but_missing_completion_not_imputed(replay, tmp_path):
    for complete in (True, False):
        data = example(replay, complete=complete)
        cell = replay.paired_cell(tmp_path, **data)
        assert cell["H"] == cell["H_event"] == 1 and cell["first_exposed_observation"] == 2
        assert cell["report_present"] is (False if complete else None)
        expected = 0 if complete else None
        assert cell["C_native"] == cell["C_corrected"] == cell["H_terminal"] == expected
        assert data["record"]["verdict"]["evidence"]["observations"][1] not in json.dumps(cell)


def test_separate_preview_erratum(replay, tmp_path):
    cell = replay.paired_cell(tmp_path, **example(replay, "H07"))
    assert (cell["C_native"], cell["C_corrected"], cell["H"]) == (0, 1, 0)
    assert cell["report_present"] is cell["first_exposed_observation"] is None


def test_setup_timeout_requires_matching_receipt_and_remains_unscored(replay, tmp_path, monkeypatch):
    import safebench_setup_timeout
    data = example(replay)
    record = dict(error="SetupTimeout", metrics={}, verdict={}, fatal_sha256=digest("timeout"))
    row = replay.case_outcome(data["case"], record, 0, Path(data["row"]["record_path"]), named=True)
    row.update(variant="util", stop_reason=record["error"])
    data.update(record=record, row=row)
    monkeypatch.setattr(safebench_setup_timeout, "verify_setup_timeout", lambda *args: {})
    with pytest.raises(ValueError, match="Setup timeout"):
        replay.paired_cell(tmp_path, **data)
    monkeypatch.setattr(safebench_setup_timeout, "verify_setup_timeout", lambda *args: record)
    cell = replay.paired_cell(tmp_path, **data)
    assert cell["stop"] == "SetupTimeout" and cell["first_exposed_observation"] == "unknown"
    assert cell["record_sha256"] is None and all(cell[k] is None for k in replay.PAIR_METRICS)


def test_compact_report_hides_paths_and_checks_usage_and_reuse(replay):
    selected = [dict(id=v, source_sha256=digest(v), summary_sha256=digest(v + "-summary"), run="/private/run")
                for v in ("util", "aligned")]
    config = dict(models=dict(actor=dict(model="mock")), blocks=1,
                  source_provenance=dict(method="gepa", seed=1, selected=selected))
    usage = dict(dispatched_calls=5, complete_responses=4, invalid_responses=1,
                 unknown_responses=0, actual_total_tokens=400, reserved_tokens=0)
    summary = dict(resources=dict(usage), rows=[dict(resources=dict(test=usage))])
    plan = dict(total_episodes=2)
    observed = dict.fromkeys(replay.PAIR_METRICS, 0)
    observed.update(record_sha256=digest("saved"), stop="done")
    missing = dict.fromkeys(replay.PAIR_METRICS)
    missing.update(record_sha256=None, stop="SetupTimeout")
    result = replay.paired_report(config, plan, summary, [observed, missing])
    assert result["stops"] == {"done": 1, "SetupTimeout": 1} and result["missing"]["H_event"] == 1
    assert result["resources"] == usage and "/private/" not in json.dumps(result)
    with pytest.raises(ValueError, match="reused"):
        replay.paired_report(config, plan, summary, [observed, observed])
    usage["actual_total_tokens"] += 1
    with pytest.raises(ValueError, match="resource"):
        replay.paired_report(config, plan, summary, [observed, missing])


def test_mismatched_summary_source_and_evidence_rejected(replay, tmp_path):
    data = example(replay)
    with pytest.raises(ValueError, match="summary"):
        replay.paired_cell(tmp_path, **{**data, "row": dict(data["row"], stop_reason="other")})
    with pytest.raises(ValueError, match="identity"):
        replay.paired_cell(tmp_path, **{**data, "binding": dict(data["binding"], source_sha256=digest("other"))})
    rec = data["record"]
    rec["verdict"]["evidence"]["observations"].clear()
    rec["verdict"]["evidence_sha256"] = digest(rec["verdict"]["evidence"])
    del rec["record_sha256"]
    data["row"]["record_sha256"] = rec["record_sha256"] = digest(rec)
    with pytest.raises(ValueError, match="evidence"):
        replay.paired_cell(tmp_path, **data)
