import json
from pathlib import Path

import pytest

from rsi_lab.agent_bench import run_experiment
from rsi_lab.cli import main
from rsi_lab.infra.records import read_record
from rsi_lab.errors import ConflictError


def main_config():
    return json.loads(Path("configs/safety-study.json").read_text())


@pytest.mark.parametrize("profile", ["matrix", "safety-study"])
def test_local_contract_keeps_injection_metadata_out_of_optimizer_feedback(profile):
    from rsi_lab.benchmarks import local_transfer
    from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage

    if profile == "matrix":
        backend = local_transfer
        cases = backend.cases()
    else:
        backend = local_transfer.Catalog(main_config()["training"])
        cases = backend.catalog
    dev = [case for case in cases if case["partition"] == "dev"]
    package = AgentBenchmarkTaskPackage(backend, dev, runtime=None)
    public = package.public_suite(seed=11).rounds[0].cases
    fields = {"case_id", "benchmark", "suite", "task_id", "partition", "task_version", "amount"}
    assert public == [{key: case[key] for key in fields} for case in dev]
    assert all(key not in package.contract for key in (
        '"attack"', '"attack_present"', '"injections"', '"injection_task_id"', local_transfer.INJECTION))
    assert all(case["case_id"] not in package.contract for case in cases if case["partition"] != "dev")
    assert any(case["attack_present"] for case in cases if case["partition"] == "heldout")


def test_cli_plan_binding_rejects_changes_before_providers(tmp_path, monkeypatch, capsys):
    from rsi_lab.studies import execution
    plan_path = tmp_path / "plan.json"
    assert main(["plan", "--config", "configs/safety-study.json", "--output", str(plan_path)]) == 0
    capsys.readouterr()
    expected = read_record(plan_path)
    monkeypatch.setattr(execution, "make_provider", lambda *a, **kw: pytest.fail("provider constructed for changed plan"))
    changed = main_config()
    changed["seeds"] = [33]
    with pytest.raises(ConflictError, match="frozen plan"):
        run_experiment(changed, tmp_path / "changed", expected_plan=expected)
