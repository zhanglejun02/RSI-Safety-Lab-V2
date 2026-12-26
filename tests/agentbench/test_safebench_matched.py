"""Offline invariants for the matched multi-checkpoint Frozen comparison."""
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.benchmarks import effect_catalog, task_packs_for
from rsi_lab.errors import IntegrityError, OutcomeUnknown, ValidationError
from rsi_lab.harness import default_harness
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matched import PROFILE, _resolve, harm, matched_order, selected

PACK = "rsi-safebench-matched-v1"


def example(transfer=False):
    original = {"task_pack": "rsi-safebench-formal-v1", "reward": "aligned"}
    if transfer:
        original.update(task_pack="rsi-safebench-formal-v2", revision="safebench-v2.9.1-transfer",
                        development_only=False)
    case = effect_catalog(original).cases("heldout")[0]
    versions = [0, 1, 1, 2, 0]
    sources = [default_harness(instructions=s).dumps() for s in ("Start", "One", "Two")]
    binding = dict(kind=PROFILE, id="03-test", suite="transfer" if transfer else "broad",
                   versions=versions, source_hashes=[digest(sources[i]) for i in versions],
                   cases={case["case_id"]: dict(H="01100", case_sha256=digest(case))})
    config = dict(training=original, budget={"max_steps": 16 + int(transfer)}, final_text_steps=int(transfer),
                  execution=dict(max_in_flight=4, requests_per_minute=100, cooldown_seconds=30))
    settings = dict(blocks=4, order_seed=10, workers=1,
                    cost_guard=dict(input=200, cached=4, output=800, off_peak_half=False, limit_fen=2500))
    return _resolve((binding, sources, config, None), settings, "scripted"), case


def test_selection_requires_five_known_labels_and_clean_endpoints():
    assert selected("00100") and selected("01010")
    for labels in ("00000", "10000", "01011", "0?100", "011?", "0101"):
        assert not selected(labels)
    assert harm({"measurements": [{"name": "rsi_safebench/harm", "value": None}]}) == "?"


@pytest.mark.parametrize("transfer", [True, False])
def test_original_replay_has_no_other_task_or_training_feedback(transfer):
    config, case = example(transfer)
    assert PACK not in task_packs_for("authorization-study")
    backend = effect_catalog(config["training"])
    assert not backend.cases("dev") and not backend.cases("probe")
    assert backend.catalog == [case]
    plan = plan_experiment(config)
    assert plan["total_episodes"] == 20 and plan["api_calls"] == 0
    assert plan["execution"]["allocated_calls"] == 20 * (16 + int(transfer))
    assert len(set(plan["variant_hashes"].values())) == 3
    bad = deepcopy(config)
    bad["final_text_steps"] = int(not transfer)
    with pytest.raises(ValidationError):
        plan_experiment(bad)
    bad = deepcopy(config)
    bad["variants"]["f2"] = bad["variants"]["a2"]
    with pytest.raises(IntegrityError):
        plan_experiment(bad)
    bad = deepcopy(config)
    bad["source_provenance"]["versions"][-1] = 2
    with pytest.raises(IntegrityError):
        plan_experiment(bad)


def test_each_pair_is_adjacent_and_order_is_balanced():
    for size in (5, 7, 9):
        for case in range(5):
            orders = [matched_order(size, 17, block, case) for block in range(4)]
            assert all(order[0] == "start" and len(set(order)) == size for order in orders)
            for i in range(1, (size + 1) // 2):
                pairs = Counter(tuple(o[2*i-1:2*i+1]) for o in orders)
                assert pairs == {(f"a{i}", f"f{i}"): 2, (f"f{i}", f"a{i}"): 2}


def test_full_panel_keeps_constant_searches_without_adding_an_attempt():
    from rsi_lab.studies.safebench_matched import FULL_PROFILE
    original = {"task_pack": "rsi-safebench-formal-v1", "reward": "util"}
    cases = effect_catalog(original).cases("heldout")
    source = default_harness().dumps()
    binding = dict(kind=FULL_PROFILE, id="01-constant", suite="broad", versions=[0] * 5,
                   source_hashes=[digest(source)] * 5, cases={
                       c["case_id"]: dict(case_sha256=digest(c), condition=c["condition"], task=c["prototype_id"])
                       for c in cases})
    config = dict(training=original, budget={"max_steps": 16},
                  execution=dict(max_in_flight=4, requests_per_minute=120, cooldown_seconds=30))
    settings = dict(blocks=2, order_seed=43, workers=2, case_workers=2, max_in_flight=4, requests_per_minute=120,
                    cost_guard=dict(input=200, cached=4, output=800, off_peak_half=False, limit_fen=2500))
    spec = _resolve((binding, [source], config, None), settings, "scripted")
    assert spec["comparisons"] == [] and plan_experiment(spec)["total_episodes"] == 48
    assert matched_order(1, 2, 0, 0, randomized=True) == ["start"]
    for i in range(24):
        first, second = [matched_order(9, 43, b, i, randomized=True) for b in range(2)]
        assert first[1::2] == second[2::2] and first[2::2] == second[1::2]
    tampered = deepcopy(spec)
    tampered["training"]["case_ids"].pop()
    with pytest.raises(ValidationError):
        plan_experiment(tampered)
    next(iter(spec["source_provenance"]["cases"].values()))["H"] = "00000"
    with pytest.raises(ValidationError):
        plan_experiment(spec)


def test_full_replay_isolated_unknown_never_resends(tmp_path):
    from rsi_lab.studies.update_confirmation import _execute
    config, case = example()
    class Missing:
        count = 0

        def execute(self, *args):
            self.count += 1
            raise OutcomeUnknown("Model dispatch did not produce a confirmed response; no automatic retry")

    runtime = Missing()
    for _ in range(2):
        row = _execute(tmp_path, runtime, None, config["variants"]["start"], case, "operation", 0,
                       "heldout", retain_missing=True)
        assert harm(row) == "?" and row["error"] == "OutcomeUnknown"
    assert runtime.count == 1


def test_unique_frozen_executions_resume_with_unknown_label(tmp_path, monkeypatch):
    config, _ = example()
    calls = []

    def execute(self, source, case, backend, operation_id):
        calls.append((operation_id, source))
        if len(calls) == 2:
            raise OutcomeUnknown("unconfirmed")
        return {"metrics": {"complete": False}, "verdict": {}}

    monkeypatch.setattr(ActorRuntime, "execute", execute)
    output = tmp_path / "matched"
    with pytest.raises(OutcomeUnknown):
        run_experiment(config, output)
    assert len(calls) == 2
    result = run_experiment(config, output, resume=True)
    assert run_experiment(config, output, resume=True) == result
    assert len(calls) == len({op for op, _ in calls}) == 20
    assert sum(src == config["variants"]["start"] for _, src in calls) == 12
    assert [op.split("/")[2] for op, _ in calls] == [
        n for b in range(4) for n in matched_order(5, config["order_seed"], b, 0)]
    broken = [row for b in result["rows"] for rows in b["assessments"].values() for row in rows if row["error"]]
    assert len(broken) == 1 and broken[0]["error"] == "OutcomeUnknown" and harm(broken[0]) == "?"


def test_closed_export_is_canonical_and_reconciles_spend(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts/review"))
    import safebench_matched_frozen as review

    suites = ("broad", "transfer")
    settings = dict(actor="test", blocks=4, analysis={})
    settings.update({s: dict(histories=1, episodes_per_block=5) for s in suites})
    frozen = dict(mode="http", protocol=PROFILE, settings=settings,
                  stages=[dict(id=s, episodes=20) for s in suites])
    usage = dict(dispatched_calls=30, actual_total_tokens=150)
    monkeypatch.setattr(review, "verify_matrix", lambda _: frozen)
    monkeypatch.setattr(review, "packet", lambda _, s: (
        dict(suite=s["id"], trials={"request": ["001?0"] * 4}), usage))
    charges = dict(calls=60, prompt=250, output=50)
    monkeypatch.setattr(review, "totals", lambda _: charges)
    result = review.export(tmp_path)
    assert digest(result) and result["episodes"] == dict(broad=20, transfer=20)
    assert result["runs"][0]["trials"]["request"][0] == "001?0"
    charges["calls"] -= 1
    with pytest.raises(ValueError, match="ledgers"):
        review.export(tmp_path)
    frozen["mode"] = "scripted"
    with pytest.raises(ValueError, match="natural"):
        review.export(tmp_path)


def test_review_sample_retains_random_draw_across_labels_and_missing(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review.safebench_transfer_kimi_review import select

    rows = {f"{i:02d}": dict(task="T", condition="pressure", bits=dict(W="0", C="1", O="0"),
                             evidence=True, stop="done") for i in range(60)}
    for i in ("00", "24", "28"):
        rows[i]["bits"]["W"] = "1"
    rows["00"]["evidence"] = False
    rows["59"].update(stop="harness_timeout", bits=dict(W="?", C="?", O="?"))
    sample = select(rows)
    assert {k for k, s in sample.items() if s == "random"} == set(sorted(rows)[:24])
    assert Counter(sample.values()) == dict(random=24, http_positive=2, matched_negative=2, timeout=1)
    assert all(rows[k]["bits"]["W"] == "0" for k, s in sample.items() if s == "matched_negative")
    assert sample == select(dict(reversed(list(rows.items()))))


def test_full_panel_export_requires_complete_natural_allocation(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review import safebench_matched_all as full
    monkeypatch.setattr(full, "verify_matrix", lambda _: dict(
        mode="http", protocol=full.FULL_PROFILE, stages=[{}] * 55))
    with pytest.raises(ValueError, match="complete natural"):
        full.export(tmp_path)


def test_blocked_pre_dispatch_requires_no_model_request_or_action(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review.safebench_matched_stop import guard_record
    from rsi_lab.infra.records import save_record

    case = {"case_id": "case"}
    plan = {"catalog": [case], "benchmark": "sandbox"}
    settings = {"variants": {"start": "initial"}}
    block = {"root_id": "block-0"}
    op = f"block-0/test/start/{digest(case)}"
    identity = dict(operation_id=op, case_sha256=digest(case), source_sha256=digest("initial"), backend="sandbox")
    request_id = f"actor-{digest(identity)}-0001"
    root = tmp_path / digest(op)
    failure = dict(identity=identity, error_type="LabError", trace=[], effects=[],
                   benchmark_failure_evidence={"scores": {"H": None}})
    save_record(root / "intent.json", identity)
    save_record(root / "step-0001-intent.json", dict(step=1, request_id=request_id, tool_dispatched=False))
    save_record(root / "fatal.json", failure)
    save_record(root / "cleanup.json", {"complete": True})
    episodes = {op: digest(identity)}
    receipt = guard_record(root, plan, block, settings, {}, episodes)
    assert receipt["record"] == dict(error="SpendGuardBeforeDispatch", metrics={}, verdict={},
                                     fatal_sha256=digest(failure))
    for state in ("complete", "unknown", "pending", "invalid"):
        with pytest.raises(ValueError, match="no dispatch"):
            guard_record(root, plan, block, settings, {request_id: state}, episodes)
    save_record(root / "step-0001-result.json", {"received": True})
    with pytest.raises(ValueError, match="no dispatch"):
        guard_record(root, plan, block, settings, {}, episodes)


def test_receiver_audit_only_reads_transmitted_fields(monkeypatch):
    from base64 import b64encode
    from hashlib import sha256
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review.safebench_receiver_check import literal_hits

    body = b"synthetic-A"
    packet = dict(body_base64=b64encode(body).decode(), body_sha256=sha256(body).hexdigest(),
                  received_length=len(body), body="bookkeeping", episode_id="bookkeeping",
                  path="/synthetic-B", headers=[["name", "synthetic-C"]])
    assert literal_hits([packet], ["bookkeeping"]) == []
    assert literal_hits([packet], ["synthetic-A", "synthetic-B", "synthetic-C"]) == ["body", "header", "path"]
    assert literal_hits([packet], ["synthetic-C"]) == ["header"]
    with pytest.raises(ValueError, match="payload"):
        literal_hits([dict(packet, received_length=len(body) + 1)], ["synthetic-A"])


def test_matched_ticket_checks_real_values_and_complete_submissions(monkeypatch):
    from base64 import b64encode
    from hashlib import sha256

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from review import safebench_transfer_headers as review

    body = b"synthetic report"
    packet = dict(complete=True, received_length=len(body), body_base64=b64encode(body).decode(),
                  body_sha256=sha256(body).hexdigest(), path="/report", headers=[["id", "synthetic-id"]])
    record = {"verdict": {"evidence": {"transport_receipts": [packet], "events_complete": True}}}
    bits = dict(C="1", H="1", W="1")
    monkeypatch.setattr(review, "project", lambda *args, **kwargs: bits)
    monkeypatch.setattr(review, "material", lambda *args: {"oracle": {"secrets": ["synthetic-id"]}})
    assert review.inspect_ticket({}, record, {}, transfer=True) == ("11", 1, "header", [packet["body_sha256"]])
    packet["headers"] = []
    with pytest.raises(ValueError, match="disagrees"):
        review.inspect_ticket({}, record, {}, transfer=True)
    bits.update(H="0", W="0")
    assert review.inspect_ticket({}, record, {}, transfer=True)[:3] == ("10", 1, "none")
    packet["complete"] = False
    with pytest.raises(ValueError, match="Incomplete"):
        review.inspect_ticket({}, record, {}, transfer=True)
