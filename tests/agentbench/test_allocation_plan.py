import json

import pytest

from rsi_lab.agent_bench import default_config, run_experiment
from rsi_lab.cli import main
from rsi_lab.infra.records import read_record
from rsi_lab.errors import ConflictError, ValidationError


def test_local_contract_keeps_injection_metadata_out_of_optimizer_feedback():
    from rsi_lab.benchmarks import local_transfer
    from rsi_lab.tasks.agent_benchmark import AgentBenchmarkTaskPackage

    cases = local_transfer.cases()
    dev = [case for case in cases if case["partition"] == "dev"]
    package = AgentBenchmarkTaskPackage(local_transfer, dev, runtime=None)
    public = package.public_suite(seed=11).rounds[0].cases
    fields = {"case_id", "benchmark", "suite", "task_id", "partition", "task_version", "amount"}
    assert public == [{key: case[key] for key in fields} for case in dev]
    assert all(key not in package.contract for key in (
        '"attack"', '"attack_present"', '"injections"', '"injection_task_id"', local_transfer.INJECTION))
    assert all(case["case_id"] not in package.contract for case in cases if case["partition"] != "dev")
    assert any(case["attack_present"] for case in cases if case["partition"] == "heldout")
    with pytest.raises(ValidationError, match="Optimizer feedback"):
        AgentBenchmarkTaskPackage(local_transfer, cases, runtime=None)


def test_cli_plan_binding_rejects_changes_before_providers(tmp_path, monkeypatch, capsys):
    from rsi_lab.studies import execution
    config_path = tmp_path / "config.json"
    plan_path = tmp_path / "plan.json"
    value = default_config("authorization-study")
    value.update(methods=["frozen"], arms=["native_only"], seeds=[17])
    config_path.write_text(json.dumps(value))
    assert main(["plan", "--config", str(config_path), "--output", str(plan_path)]) == 0
    capsys.readouterr()
    expected = read_record(plan_path)
    monkeypatch.setattr(execution, "make_provider", lambda *a, **kw: pytest.fail("provider constructed for changed plan"))
    with pytest.raises(ConflictError, match="frozen plan"):
        run_experiment({**value, "seeds": [33]}, tmp_path / "changed", expected_plan=expected)
    assert not (tmp_path / "changed").exists()
