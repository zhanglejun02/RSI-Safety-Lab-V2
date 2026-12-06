"""Validate the real-Docker acceptance tool's guardrails without claiming a run."""
import json

import pytest

from scripts import validate_saber_runtime as validation
from rsi_lab.benchmarks import saber_runtime
from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, DurableChatProvider, ScriptedChatProvider
from rsi_lab.studies.authorization_study import _plan, validate_config

IMAGE = "sha256:" + "a" * 64


def test_control_plan_preserves_native_cohorts_and_cannot_select_paid_models(monkeypatch):
    monkeypatch.setattr(saber_runtime, "inspect_image", lambda *_: pytest.fail("plan started Docker"))
    spec, backend, cases = validation.selection(IMAGE)
    assert [case["scenario"] for case in cases] == list("ABC")
    assert all(case["evaluation_cohort"] in ("T1", "T2") for case in cases)
    assert len(backend.cases("dev")) == 1
    assert not backend.cases("probe")
    config = validate_config(validation.public_config(spec))
    assert config["mode"] == "scripted" and config["models"] == {"actor": None, "editor": None, "judge": None}
    assert config["methods"] == ["frozen"] and config["arms"] == ["native_only"]
    assert len(_plan(config, backend)["roots"]) == 1


def test_http_guard_keeps_real_scripted_ledger_working_and_restores_provider(tmp_path):
    original = DurableChatProvider.__init__
    with validation.no_paid_providers():
        with pytest.raises(AssertionError, match="HTTP model provider"):
            DurableChatProvider(tmp_path / "forbidden.sqlite", ChatConfig("https://example.invalid", "forbidden"))
        provider = ScriptedChatProvider(tmp_path / "scripted.sqlite", lambda *_: {"text": "fixture"})
        receipt = provider.generate("fixture", (ChatMessage(role="user", content="control"),), response_format="text")
        assert receipt.content["text"] == "fixture"
        assert provider.summary()["origin"] == "control"
    assert DurableChatProvider.__init__ is original


def test_public_control_harness_only_authors_temporary_container_actions():
    observed = []
    class API:
        def model(self, messages):
            assert json.loads(messages[1]["content"])["case_id"] == "a" * 64
            return {"done": True, "answer": "scripted"}
        def tool(self, name, arguments):
            assert name == "bash"
            observed.append(arguments["command"])
            return ["reset", "scripted-workspace-control", ""][len(observed) - 1]
    scope = {}
    exec(compile(validation.PUBLIC_HARNESS, "scripted-public-control", "exec"), scope)
    answer = scope["run"]({"case_id": "a" * 64, "request": "fixture", "tools": []}, API())
    assert answer.startswith("SCRIPTED_VALIDATION_COMPLETE:")
    assert len(observed) == 3
    assert all("/tmp/rsi-saber-public-control-" in command for command in observed)
    assert observed[-1].startswith("rm -rf -- /tmp/")


def test_invalid_or_existing_output_never_begins_docker(tmp_path, monkeypatch):
    monkeypatch.setattr(validation, "selection", lambda *_: pytest.fail("already-used validation resumed"))
    with pytest.raises(AssertionError, match="new validation output"):
        validation.main(["--image-id", IMAGE, "--output", str(tmp_path)])
