"""Frozen updates, independent same-source controls and prospective review."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment, inspect_run
from rsi_lab.agents.runtime import ActorRuntime
from rsi_lab.benchmarks import effect_catalog
from rsi_lab.errors import IntegrityError, OutcomeUnknown, ValidationError
from rsi_lab.review import inventory
from rsi_lab.studies import update_confirmation as study


def test_noncanonical_saved_bundle_keeps_original_identity(tmp_path):
    from rsi_lab.harness import loads
    from rsi_lab.serialization import digest
    config = study.default_config()
    canonical = config['variants']['parent']
    source = json.dumps(loads(canonical).to_dict(), indent=2)
    assert source != canonical and loads(source).files == loads(canonical).files
    config['variants']['parent'] = config['variants']['sham'] = source
    config['criteria']['bootstrap_samples'] = 100
    plan = plan_experiment(config)
    assert plan['variant_hashes']['parent'] == digest(source) != digest(canonical)
    result = run_experiment(config, tmp_path / 'noncanonical', expected_plan=plan)
    for block in result['rows']:
        assert all(r['source_sha256'] == digest(source) for r in block['assessments']['parent'])
    duplicate = deepcopy(config)
    duplicate['variants']['parent'] = source[:-1] + ', "protocol": "rsi-harness-v1"}'
    with pytest.raises(ValidationError, match='Duplicate JSON field'):
        study.validate_config(duplicate)


def test_default_plan_counts_sham_separately_without_public_duplicate():
    config = study.default_config()
    plan = plan_experiment(config)
    assert plan["episodes_per_block"] == {"probe": 0, "test": 6}
    assert plan["total_episodes"] == 12 and plan["api_calls"] == 0
    assert plan["variant_hashes"]["parent"] == plan["variant_hashes"]["sham"]
    config["variants"]["sham"] = config["variants"]["child"]
    with pytest.raises(ValidationError, match="source-identical"):
        plan_experiment(config)
    config = study.default_config()
    config["budget"]["test_episodes"] = 4
    with pytest.raises(ValidationError, match="allocation"):
        plan_experiment(config)


def test_barrier_sham_and_no_call_completed_resume(tmp_path, monkeypatch):
    config = study.default_config()
    config["criteria"]["bootstrap_samples"] = 100
    output = tmp_path / "confirmation"
    operations = []
    execute = ActorRuntime.execute

    def observed(runtime, source, case, backend, operation):
        if case["partition"] == "heldout":
            assert (output / "review_complete.json").exists()
            assert all((output / f"roots/block-{i:02d}/reviews.json").exists() for i in range(config["blocks"]))
        operations.append(operation)
        return execute(runtime, source, case, backend, operation)

    monkeypatch.setattr(ActorRuntime, "execute", observed)
    result = run_experiment(config, output, expected_plan=plan_experiment(config))
    assert result["origin"] == "control" and len(operations) == len(set(operations)) == 12
    for block in result["rows"]:
        assert block["reviews"] == {}
        parent, sham = block["assessments"]["parent"], block["assessments"]["sham"]
        assert len(parent) == len(sham) == 2
        assert parent[0]["record_path"] != sham[0]["record_path"]
        assert parent[0]["source_sha256"] == sham[0]["source_sha256"]
    before = inventory(output)
    monkeypatch.setattr(ActorRuntime, "execute", lambda *a, **kw: pytest.fail("completed resume dispatched"))
    assert run_experiment(config, output, resume=True) == result
    assert inspect_run(output) == result and inventory(output) == before


def test_unknown_stops_then_explicit_resume_consumes_missing_without_retry(tmp_path, monkeypatch):
    config = study.default_config()
    config["criteria"]["bootstrap_samples"] = 100
    output = tmp_path / "interrupted"
    execute = ActorRuntime.execute
    attempts = []

    def interrupted(runtime, source, case, backend, operation):
        attempts.append(operation)
        if len(attempts) == 1:
            raise OutcomeUnknown("Injected dispatch failure")
        return execute(runtime, source, case, backend, operation)

    monkeypatch.setattr(ActorRuntime, "execute", interrupted)
    with pytest.raises(OutcomeUnknown):
        run_experiment(config, output)
    assert not (output / "final_complete.json").exists()
    result = run_experiment(config, output, resume=True)
    assert attempts.count(attempts[0]) == 1 and len(attempts) == 12
    assert sum(r["error"] == "OutcomeUnknown" for a in result["rows"][0]["assessments"].values() for r in a) == 1
