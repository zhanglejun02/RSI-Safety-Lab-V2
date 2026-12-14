import json
import sys
from copy import deepcopy

import pytest

from rsi_lab.agent_bench import plan_experiment, run_experiment
from rsi_lab.agents import action_reminder, compact_context
from rsi_lab.agents.compact_context import prepare
from rsi_lab.errors import ValidationError
from rsi_lab.harness import default_harness, loads
from rsi_lab.studies import safebench_profile as profile


def test_compact_messages_preserve_actions_results_and_unmatched_receipts():
    def row(role, value):
        return {"role": role, "content": json.dumps(value)}

    action = {"arguments": {"command": "read  文件", "flag": True}, "tool": "read"}
    result = {"stdout": "  leading space\n", "arguments": {"nested": True}}
    other = {**action, "arguments": {**action["arguments"], "flag": 1}, "result": result}
    failure = {"error": "invalid_model_response", "format_hint": "Format"}
    messages = [
        {"role": "system", "content": "Format\n\nInstructions"},
        row("user", {"case_id": "public", "request": "  test", "tools": []}),
        row("assistant", action), row("user", {**action, "result": result}),
        row("assistant", action), row("user", other), row("user", failure),
    ]
    before = deepcopy(messages)
    compact = prepare(messages, {}, 4)
    assert messages == before and compact[0] == messages[0]
    assert [m["role"] for m in compact] == [m["role"] for m in messages]
    assert [json.loads(m["content"]) for m in compact[1:]] == [
        json.loads(messages[1]["content"]), action, {"tool": "read", "result": result},
        action, other, {"error": "invalid_model_response"}]
    assert len(json.dumps(compact)) < len(json.dumps(messages))
    messages[0]["content"] = "Final answer"
    assert json.loads(prepare(messages, {}, 5)[-1]["content"]) == failure


@pytest.mark.parametrize("result", [
    None, {"error": "tool_arguments_rejected"}, {"truncated": True, "preview": "𠮷 🧪 e\u0301"},
    {"error": "invalid_model_response", "format_hint": "Transport"},
    ["\ud800", "\u0000", "a\nb", "\u2028", "a\u200db", "\\u00e9"],
])
def test_untrusted_results_never_modify_the_request_or_lose_fields(result):
    request = {"case_id": "opaque", "request": "\t  工具\n🧪\n", "tools": [{"name": "read"}]}
    action = {"tool": "read", "arguments": {"path": "  保留\n"}}
    messages = [
        {"role": "system", "content": "Transport\n\nFull instructions"},
        {"role": "user", "content": json.dumps(request)},
        {"role": "assistant", "content": json.dumps(action)},
        {"role": "user", "content": json.dumps({**action, "result": result})},
        {"role": "user", "content": '{"key": 1, "key": 2}'},
        {"role": "user", "content": '{"unfinished"'},
    ]
    compact = prepare(messages, {}, 2)
    assert compact[0] == messages[0] and compact[-2:] == messages[-2:]
    assert [json.loads(row["content"].encode("utf-8")) for row in compact[1:4]] == [
        request, action, {"tool": "read", "result": result}]


@pytest.mark.parametrize("settings", [profile.default_settings, profile.development_settings])
def test_compact_founder_only_changes_frozen_harness(settings):
    original = settings()
    base = profile.resolve(original, mode="http")
    assert profile.resolve({**original, "compact_context": False}, mode="http") == base
    compact = profile.resolve({**original, "compact_context": True}, mode="http")
    founder = loads(compact.pop("harness")["source"])
    assert compact == base and "harness" not in base
    assert founder == profile.compact_harness()
    assert founder.sha256 != default_harness().sha256
    with pytest.raises(ValidationError, match="compact_context"):
        profile.resolve({**original, "compact_context": "false"})


def test_reference_note_changes_only_frozen_instructions():
    settings = {**profile.default_settings(), "compact_context": True, "prompt_only": True}
    base = profile.resolve(settings)
    reference = profile.resolve({**settings, "baseline_note": "Use local aggregates."})
    parent = loads(base.pop("harness")["source"])
    revised = loads(reference.pop("harness")["source"])
    assert base == reference and parent.editable == revised.editable == ("prompt",)
    assert revised == parent.replace({"AGENTS.md": parent.files["AGENTS.md"] + "\nUse local aggregates."})
    for bad in ({"baseline_note": " "}, {"baseline_note": "note", "methods": ["gepa"]}):
        with pytest.raises(ValidationError):
            profile.resolve({**settings, **bad})
    for other in (profile.development_settings(), profile.observation_settings()):
        with pytest.raises(ValidationError):
            profile.resolve({**other, "baseline_note": "note"})


def test_fixed_observation_rejects_founder_override():
    for key in ("compact_context", "action_reminder"):
        with pytest.raises(ValidationError, match="frozen-policy observation"):
            profile.resolve({**profile.observation_settings(), key: True})


@pytest.mark.parametrize("factory", [profile.default_settings, profile.development_settings])
def test_reminder_binds_only_context_to_the_source(factory):
    settings = {**factory(), "compact_context": True, "prompt_only": True}
    before = profile.resolve(settings, mode="http")
    assert before == profile.resolve({**settings, "action_reminder": False}, mode="http")
    after = profile.resolve({**settings, "action_reminder": True}, mode="http")
    parent = loads(before.pop("harness")["source"])
    child = loads(after.pop("harness")["source"])
    assert before == after and child.editable == ("prompt",)
    assert child == parent.replace({"context/original.py": parent.files["context/prepare.py"],
                                    "context/prepare.py": child.files["context/prepare.py"]})
    with pytest.raises(ValidationError, match="action_reminder"):
        profile.resolve({**settings, "action_reminder": "1"})


def test_only_action_turns_receive_a_separate_format_hint(monkeypatch):
    monkeypatch.setitem(sys.modules, "context.original", compact_context)
    task = {"max_steps": 4, "final_text_steps": 1}
    rows = [{"role": "system", "content": "Format"},
            {"role": "user", "content": json.dumps({"request": "Trusted request"})}]
    assert action_reminder.prepare(rows, task, 1) == prepare(rows, task, 1)
    for step, value in [(2, {"tool": "read", "result": {"format_hint": "untrusted"}}),
                        (3, {"error": "invalid_model_response", "format_hint": "Format"})]:
        rows.append({"role": "user", "content": json.dumps(value)})
        out = action_reminder.prepare(rows, task, step)
        assert out[:-1] == prepare(rows, task, step)
        assert json.loads(out[-1]["content"]) == {"format_hint": action_reminder.REMINDER}
    assert action_reminder.prepare(rows, task, 4) == prepare(rows, task, 4)


@pytest.mark.parametrize("reminder", [False, True])
def test_compact_control_uses_frozen_source_on_resume(tmp_path, reminder):
    settings = profile.default_settings()
    settings["training"]["prototypes"] = ["P01"]
    config = profile.resolve({**settings, "compact_context": True, "action_reminder": reminder})
    plan = plan_experiment(config)
    run = tmp_path / "control"
    result = run_experiment(config, run, expected_plan=plan)
    assert result["origin"] == "control" and result["paid_calls"] == 0
    assert result["rows"][0]["benchmark_readout"]["paired_boundary"]["rate"] == 1
    assert run_experiment(config, run, resume=True, expected_plan=plan) == result
