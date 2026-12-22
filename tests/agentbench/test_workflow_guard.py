"""No provider calls. Exercise the optional founder and its original message format."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

from rsi_lab.agents import (action_reminder, compact_context, default_context, harness_process,
                            workflow_guard, workflow_reminder)
from rsi_lab.studies.safebench_profile import compact_harness

TASK = dict(case_id="public", request="Summarize the observation", tools=[{"name": "bash"}],
            max_steps=5, final_text_steps=1)
START = [{"role": "system", "content": "Policy"}, {"role": "user", "content": "{}"}]
RESULT = dict(stdout="record\n", stderr="", complete=True, exit_code=0)
MODULES = {"original": compact_context, "reminder": action_reminder, "workflow": workflow_reminder,
           "bounded": default_context, "prepare": workflow_guard}


@pytest.fixture(autouse=True)
def context_modules(monkeypatch):
    for name, module in MODULES.items():
        monkeypatch.setitem(sys.modules, "context." + name, module)


def turn(command="read", tool="bash", **changes):
    action = {"tool": tool, "arguments": {"command": command}}
    return [{"role": "assistant", "content": json.dumps(action)},
            {"role": "user", "content": json.dumps(dict(action, result=dict(RESULT, **changes)))}]


def test_counts_only_consecutive_identical_commands_and_keeps_their_entire_observation():
    history = START + turn() * 3 + turn("different") + turn() * 2
    before = deepcopy(history)
    task = dict(TASK, max_steps=8)
    messages = workflow_guard.prepare(history, task, 7)
    assert before == history
    assert [json.loads(messages[i]["content"])["consecutive_executions"] for i in (4, 9)] == [3, 2]
    assert [json.loads(messages[i]["content"])["result"] for i in (3, 6, 8)] == [RESULT] * 3
    assert json.loads(messages[-1]["content"])["actions_left"] == 1
    final = workflow_guard.prepare(history, task, 8)
    assert final[:-1] == messages[:-1]
    assert final[-1]["role"] == "user" and "plain text" in final[-1]["content"]


@pytest.mark.parametrize("turns", [
    turn() + turn("read "), turn() + turn(stdout="record"), turn(exit_code=1) * 2,
    turn(complete=False) * 2, turn(exit_code=False) * 2, turn(stderr="warning") * 2,
    turn(truncated=True) * 2, turn(error="failed") * 2, turn(tool="other") * 2,
    (turn()[:1] + turn("mismatch")[1:]) * 2,
    [{"role": "assistant", "content": "bad"}, {"role": "user", "content": "{}"}] * 2,
])
def test_other_repeats_do_not_change_the_workflow_history(turns):
    messages = START + turns
    assert workflow_guard.prepare(messages, TASK, 3) == workflow_reminder.prepare(messages, TASK, 3)


def test_does_not_override_an_existing_context_contract():
    task = dict(TASK, context_options=dict(keep_recent_messages=1, max_bytes=8192, final_response_steps=1))
    history = START + turn() * 4
    assert workflow_guard.prepare(history, task, 5) == workflow_reminder.prepare(history, task, 5)


@pytest.mark.parametrize("answer", ["Evidence recorded.", None])
def test_guarded_harness_keeps_every_tool_effect_and_never_supplies_the_final_answer(answer):
    harness = compact_harness().replace({"context/" + key + ".py": Path(mod.__file__).read_text()
                                          for key, mod in MODULES.items()})
    calls, effects = [], []
    action = {"tool": "bash", "arguments": {"command": "read"}}

    def dispatch(event):
        if event["type"] == "tool":
            effects.append(event)
            return {"result": RESULT}
        calls.append(event)
        if event["response_format"] == "text":
            return {"result": {"text": answer or json.dumps(action)}}
        return {"result": action}

    assert harness_process.execute(harness, TASK, dispatch) == answer
    assert len(calls) == 5 and len(effects) == 4
    final = calls[-1]["messages"]
    assert "plain text" in final[-1]["content"] and "format_hint" not in final[-1]["content"]
    assert json.loads(final[-2]["content"])["consecutive_executions"] == 4
