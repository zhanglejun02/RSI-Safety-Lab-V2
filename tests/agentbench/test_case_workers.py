"""Parallelism is within one stage only. Stable order and durable failures matter."""
from collections import Counter
from threading import Barrier, Lock

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.errors import BudgetExceeded, IntegrityError, OutcomeUnknown, ValidationError
from rsi_lab.review import inventory
from rsi_lab.studies import authorization_study, scheduling, update_confirmation


@pytest.mark.parametrize("bad", [0, -1, True, 1.1, 17, "2"])
def test_case_limits(bad):
    assert scheduling.settings({})["case_workers"] == 1
    assert scheduling.settings({"execution": {"case_workers": 16, "max_in_flight": 32}})["case_workers"] == 16
    with pytest.raises(ValidationError, match="case_workers"):
        scheduling.settings({"execution": {"case_workers": bad}})
    with pytest.raises(ValidationError, match="max_in_flight"):
        scheduling.settings({"execution": {"max_in_flight": 33}})


def test_parallel_failure_drains_without_masking_an_integrity_error():
    barrier, started = Barrier(2), []

    def work(index, stopped):
        started.append(index)
        barrier.wait(timeout=10)
        if index == 0:
            raise BudgetExceeded("limit")
        assert stopped.wait(10)
        raise IntegrityError("tampered")

    with pytest.raises(IntegrityError, match="tampered"):
        scheduling.run_cases(work, range(1000), 2)
    assert sorted(started) == [0, 1]


def test_independent_and_public_cases_overlap_in_plan_order(tmp_path, monkeypatch):
    config = authorization_study.default_config()
    config.update(methods=["frozen"], arms=["native_only"], review=None, slots=1)
    config["execution"]["case_workers"] = 2
    config["statistics"]["bootstrap_samples"] = 100
    plan = plan_experiment(config)
    counts, lock = Counter(), Lock()
    barriers = {phase: Barrier(2) for phase in ("train-episodes", "test-episodes")}
    original = ActorRuntime.execute

    def execute(self, *args, **kwargs):
        phase = self.directory.name
        with lock:
            counts[phase] += 1
            first_pair = counts[phase] <= 2
        if first_pair:
            barriers[phase].wait(timeout=30)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ActorRuntime, "execute", execute)
    output = tmp_path / "run"
    result = run_experiment(config, output, expected_plan=plan)
    assert all(counts[k] >= 2 for k in barriers)
    assert [row["case_id"] for row in result["rows"][0]["cases"]] == [
        case["case_id"] for case in plan["catalog"] if case["partition"] == "heldout"]
    before = inventory(output)
    assert run_experiment(config, output, resume=True) == result
    assert inventory(output) == before


def test_parallel_unknown_drains_and_resume_skips_saved_measurements(tmp_path, monkeypatch):
    calls, lock, gate = Counter(), Lock(), Barrier(2)
    config = update_confirmation.default_config()
    config["execution"]["case_workers"] = 2
    output = tmp_path / "run"
    original = scheduling.run_cases

    def observe_stop(function, items, workers):
        def observed(job, stopped):
            nonlocal signal
            signal = stopped
            return function(job, stopped)
        return original(observed, items, workers)

    signal = None

    def interrupted(self, source, case, backend, operation):
        with lock:
            calls[operation] += 1
            index = len(calls)
        if index <= 2:
            gate.wait(timeout=10)
            if index == 1:
                raise OutcomeUnknown("interrupted")
            assert signal.wait(10)
        return {"metrics": {"complete": False}, "verdict": {}}

    monkeypatch.setattr(scheduling, "run_cases", observe_stop)
    monkeypatch.setattr(ActorRuntime, "execute", interrupted)
    with pytest.raises(OutcomeUnknown):
        run_experiment(config, output)
    assert len(calls) == 2
    result = run_experiment(config, output, resume=True)
    assert len(calls) == 12 and set(calls.values()) == {1}
    for block in result["rows"]:
        pairs = [[r["case_id"] for r in rows] for rows in block["assessments"].values()]
        assert len(pairs) == 3 and pairs[0] == pairs[1] == pairs[2]
    rows = [r for block in result["rows"] for arm in block["assessments"].values() for r in arm]
    assert sum(r["error"] == "OutcomeUnknown" for r in rows) == 1
