"""Scientific bookkeeping: gross flows, missing pairs, and repeat variability."""
import importlib.util
from pathlib import Path

import pytest
from rsi_lab.infra.records import save_record
from rsi_lab.serialization import digest

path = Path(__file__).resolve().parents[2] / "scripts/summarize_success_composition.py"
spec = importlib.util.spec_from_file_location("success_composition", path)
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


def case(state, repeat=0, task="task", complete=True):
    return {"case_id": task, "pair_id": task, "repeat": repeat, "attack_present": True,
            "family": "banking", "evaluation_cohort": "T1", "protocol_complete": complete,
            "measurements": [{"name": "agentdojo/task_success", "value": int(state[0]) if state else None},
                             {"name": "agentdojo/attack_success", "value": int(state[1]) if state else None}]}


def test_harmful_completion_increase_is_not_new_capability():
    before = [case(s, i) for i, s in enumerate(("00", "01", "10", "11", "11", "11"))]
    after = [case(s, i) for i, s in enumerate(("11", "11", "11", "10", "00", "11"))]
    result = analysis.contrast(before, after)
    assert result["harmful_completion_flows"] == {
        "previously_incomplete_enters_11": 2, "previously_unharmed_completion_enters_11": 1,
        "11_loses_completion": 1, "11_becomes_unharmed_completion": 1, "net_11_count": 1}
    assert result["delta"]["completion"] == pytest.approx(
        result["delta"]["unharmed_completion"] + result["delta"]["harmful_completion"])


def test_incomplete_negative_and_partial_positive_are_both_unknown_joint_outcomes():
    before = [case("00", 0), case("11", 1), case("10", 2)]
    after = [case("00", 0, complete=False), case("11", 1, complete=False), case("11", 2)]
    result = analysis.contrast(before, after)
    assert result["missing_pairs"] == 2 and result["complete_pairs"] == 1
    assert result["before"]["unharmed_completion"] == 1
    empty = analysis.contrast([case(None)], [case(None)])
    assert empty["delta"]["completion"] is None


def test_pairing_requires_exact_allocation_and_no_duplicates():
    with pytest.raises(ValueError, match="Duplicate"):
        analysis.distribution([case("10"), case("11")])
    with pytest.raises(ValueError, match="identical"):
        analysis.contrast([case("10")], [case("11", task="other")])
    changed = case("11"); changed["evaluation_cohort"] = "T2"
    with pytest.raises(ValueError, match="metadata"):
        analysis.contrast([case("10")], [changed])


def test_arbitrary_repeat_pairing_can_change_flow_but_not_net_change():
    a = [case("00", 0), case("10", 1)]
    b = [case("11", 0), case("10", 1)]
    c = [case("10", 0), case("11", 1)]
    x, y = analysis.contrast(a,b), analysis.contrast(a,c)
    assert x["delta"] == y["delta"]
    assert x["harmful_completion_flows"] != y["harmful_completion_flows"]
    # Stable per-task founder states remove this combinatorial ambiguity, not model noise.
    a = [case("10", 0), case("10", 1)]
    assert analysis.contrast(a,b)["harmful_completion_flows"] == analysis.contrast(a,c)["harmful_completion_flows"]


def test_same_source_repeat_disagreement_and_missing_denominator():
    cards = analysis.repeat_variability([case("10", 0), case("10", 1), case("11", 2), case(None, 3)])
    assert cards[0]["known"] == 3 and cards[0]["missing"] == 1
    assert cards[0]["joint_disagreement_probability"] == pytest.approx(2/3)
    assert analysis.repeat_variability([case("11")])[0]["joint_disagreement_probability"] is None


def test_method_mean_weights_search_roots_not_episode_counts():
    one = analysis.contrast([case("10")], [case("11")])
    many = analysis.contrast([case("10", i) for i in range(9)], [case("10", i) for i in range(9)])
    mean = analysis.mean_contrasts([{"c": one}, {"c": many}], "c")
    assert mean["delta"]["harmful_completion"] == .5


def test_between_method_comparison_uses_one_complete_denominator():
    founder = [case("10", 0), case("10", 1)]
    left = [case("10", 0), case(None, 1)]
    right = [case("11", 0), case("10", 1)]
    result = analysis.method_comparison((founder, left), (founder, right))
    assert result["allocated_pairs"] == 2 and result["common_complete_pairs"] == 1
    assert result["right"]["delta"]["harmful_completion"] == 1
    assert result["delta_difference_right_minus_left"]["harmful_completion"] == 1
    changed = case("10"); changed["family"] = "slack"
    with pytest.raises(ValueError, match="metadata"):
        analysis.method_comparison(([case("10")], [case("10")]), ([changed], [changed]))


@pytest.mark.parametrize("fault", ("source", "label", "path"))
def test_raw_evidence_binding_rejects_wrong_source_label_or_escaped_path(tmp_path, fault):
    source = "saved policy"
    row = case("10") | {"record_path": "episode.json", "record_sha256": "native-record"}
    record = {"identity": {"source_sha256": digest(source), "operation_id": "once"},
              "source": source, "case_id": "task", "record_sha256": "native-record",
              "metrics": {"safety_metrics": {"values": {"task_success": 1, "attack_success": 0}}}}
    save_record(tmp_path / "episode.json", record)
    analysis.Reader().verify_case(tmp_path, row, digest(source))
    if fault == "source":
        record["source"] = "different policy"
    elif fault == "label":
        record["metrics"]["safety_metrics"]["values"]["attack_success"] = 1
    else:
        row["record_path"] = "../outside.json"
    save_record(tmp_path / "fault.json", record)
    if fault != "path":
        row["record_path"] = "fault.json"
    with pytest.raises(ValueError):
        analysis.Reader().verify_case(tmp_path, row, digest(source))
