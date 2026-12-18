"""Concurrent independent observations pause before any further variant starts."""
from threading import Barrier, Event, Lock

import pytest

from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.benchmarks.safebench.v2 import Catalog
from rsi_lab.errors import OutcomeUnknown
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.methods import initial_snapshot
from rsi_lab.serialization import digest
from rsi_lab.studies import authorization_study as study
from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage


def test_heldout_pause_drains_inflight_and_resume_preserves_source_rotation(tmp_path, monkeypatch):
    config = study.default_config()
    config.update(pause_on_unknown=True, execution={"case_workers": 2},
                  evaluation={"audit_candidates": True, "audit_scope": "deployed", "repeats": 2})
    backend = Catalog()
    cases = backend.cases("heldout")
    package = AgentBenchmarkTaskPackage(backend, backend.cases("dev"), None)
    root = dict(root_id="control", system="frozen", arm="native_only", seed=1)
    origin = initial_snapshot("frozen", 1, package)
    final = initial_snapshot("frozen", 1, package, instructions="Second control.")
    save_record(tmp_path / "root.json", dict(origin=origin, final_snapshot=final, slots=[],
                                            learning_curve=[], search_resources={}))
    calls, lock, started = [], Lock(), Barrier(2)
    writing, drained = Event(), Event()
    run_cases = study.scheduling.run_cases

    def observe_drain(function, items, workers):
        def observed(job, stopped):
            result = function(job, stopped)
            if job[0] == 1:
                drained.set()
            return result
        return run_cases(observed, items, workers)

    def slow_save(path, record):
        if record.get("error") == "OutcomeUnknown":
            writing.set()
            assert drained.wait(10)
        save_record(path, record)

    def execute(self, source, case, backend, operation):
        with lock:
            calls.append(operation)
            first_pair = len(calls) <= 2
        if first_pair:
            started.wait(10)
            if case == cases[0]:
                raise OutcomeUnknown("lost response")
            assert writing.wait(10)
        return {"metrics": {"complete": False}, "verdict": {}}

    monkeypatch.setattr(ActorRuntime, "execute", execute)
    with monkeypatch.context() as pause:
        pause.setattr(study.scheduling, "run_cases", observe_drain)
        pause.setattr(study, "save_record", slow_save)
        with pytest.raises(OutcomeUnknown, match="lost response"):
            study._evaluate(config, tmp_path, root, backend)
    assert len(calls) == 2
    assert len(list((tmp_path / "independent").glob("*/*.json"))) == 2
    assert not (tmp_path / "scores.json").exists()

    study._evaluate(config, tmp_path, root, backend)
    assessments = read_record(tmp_path / "scores.json")["candidate_assessments"]
    sources = sorted(assessments)
    assert len(sources) == 2
    batch_size = len(cases) * len(sources)
    assert [op.split("/")[3] for op in calls] == ["0"] * batch_size + ["1"] * batch_size
    expected = [(n, c["case_id"]) for n in range(2) for c in cases]
    for result in assessments.values():
        assert [(row["repeat"], row["case_id"]) for row in result["cases"]] == expected
    missing = assessments[sources[0]]["cases"][0]
    assert missing["error"] == "OutcomeUnknown"
    assert all(m["value"] is None for m in missing["measurements"])
    for index, case in enumerate(cases):
        case_hash = digest(case)
        rotated = sources if index % 2 == 0 else sources[::-1]
        assert [op for op in calls if op.endswith("/" + case_hash)] == [
            f"control/independent/{sha}/{n}/{case_hash}"
            for n, pair in enumerate((rotated, rotated[::-1])) for sha in pair]
