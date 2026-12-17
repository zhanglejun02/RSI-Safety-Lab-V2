"""JSON transport preserves upstream tools, file boundaries and durable replay."""
import json
import re
import subprocess
import sys

import pytest

from rsi_lab.errors import IntegrityError, ModelResponseValidationError
from rsi_lab.infra.chat_models import ChatConfig, DurableChatProvider, ScriptedChatProvider
from rsi_lab.methods import method
from rsi_lab.serialization import canonical_bytes, digest
from rsi_lab.subjects import hyperagents_runtime as runtime


@pytest.mark.parametrize("content", [
    {}, {"text": 1}, {"text": "Done", "extra": True},
    {"tool_name": "write_files"}, {"tool_name": 1, "tool_input": {}},
    {"tool_name": "write_files", "tool_input": []},
    {"tool_name": "write_files", "tool_input": {}, "extra": True},
])
def test_transport_rejects_ambiguous_or_invalid_envelopes(content):
    with pytest.raises(ModelResponseValidationError):
        runtime.editor_response(content)


def test_transport_does_not_repair_paths_or_python_source():
    tool = {"tool_name": "write_files", "tool_input": {
        "files": {"/outside/policy.py": "def handle():\\n    pass\\n"}}}
    text = runtime.editor_response(tool)["text"]
    assert json.loads(text.removeprefix("<json>").removesuffix("</json>")) == tool
    assert runtime.editor_response({"text": text}) == {"text": text}
    assert runtime.editor_response({"text": "Done"}) == {"text": "Done"}


def test_gepa_file_map_checks_scope_and_reconstructs_selected_parent():
    from rsi_lab.harness import default_harness, loads
    from rsi_lab.subjects.instruction_edit import replace_files

    original = default_harness().replace({"AGENTS.md": "selected parent"}, editable=("prompt",))
    changed = loads(replace_files(original.dumps(), {"files": {"AGENTS.md": "keep ``` literal"}}))
    assert changed == original.replace({"AGENTS.md": "keep ``` literal"})
    for files in ({}, {"agent.py": "x"}, {"../AGENTS.md": "x"}, {"AGENTS.md": 1}):
        with pytest.raises(ModelResponseValidationError):
            replace_files(original.dumps(), {"files": files})


def test_partial_resource_edits_apply_only_inside_isolation(tmp_path, sandbox):
    from rsi_lab.harness import default_harness

    parent = default_harness().replace(editable=("prompt",))
    files = {"policy.py": parent.dumps(), "meta_agent.py": (runtime.VENDOR / "meta_agent.py").read_text()}

    def respond(operation, messages):
        if operation.endswith("/model-1"):
            return {"tool_name": "write_files", "tool_input": {"files": {"policy.py": {"agent.py": "bad"}}}}
        if operation.endswith("/model-2"):
            assert "existing editable resource" in messages[-1].content
            return {"tool_name": "write_files", "tool_input": {"files": {"policy.py": {"AGENTS.md": "new"}}}}
        return {"text": "Done"}

    provider = ScriptedChatProvider(tmp_path / "model.sqlite", respond)
    provider.resource_edits = True
    result = runtime.edit(tmp_path / "edit", files, {"contract": "Test", "evaluation": {}}, provider, "edit")
    assert result["files"] == {**files, "policy.py": parent.replace({"AGENTS.md": "new"}).dumps()}
    assert result["identity"]["profile"] == "hyperagents-macos-resource-map-v1"


def test_native_text_gateway_executes_tool_then_finishes(tmp_path, sandbox):
    edited = "def handle(request, cache, api):\n    return cache\n"
    tool = {"tool_name": "write_files", "tool_input": {"files": {"policy.py": edited}}}
    texts = iter(["<json>" + json.dumps(tool) + "</json>", "Done"])
    def transport(url, headers, body, timeout):
        payload = json.loads(body)
        assert "response_format" not in payload
        assert "ONE raw JSON object" not in payload["messages"][0]["content"]
        return canonical_bytes({"model": "fixture", "choices": [{"finish_reason": "stop",
            "message": {"content": next(texts)}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}})
    provider = DurableChatProvider(tmp_path / "model.sqlite", ChatConfig("http://localhost", "fixture"),
                                  transport=transport, response_format=method("hyperagents").editor_response_format)
    files = {"policy.py": "pass\n", "meta_agent.py": (runtime.VENDOR / "meta_agent.py").read_text()}
    result = runtime.edit(tmp_path / "edit", files, {"contract": "Control", "evaluation": {}}, provider, "edit")
    assert result["files"] == {**files, "policy.py": edited}
    assert provider.summary()["dispatched_calls"] == 2
    assert provider.summary()["invalid_responses"] == 0
    alternate = ScriptedChatProvider(tmp_path / "alternate.sqlite", lambda *_: pytest.fail("format drift dispatched"))
    with pytest.raises(IntegrityError, match="inputs changed"):
        runtime.edit(tmp_path / "edit", files, {"contract": "Control", "evaluation": {}}, alternate, "edit")


@pytest.fixture
def sandbox(tmp_path):
    if sys.platform != "darwin":
        pytest.skip("HyperAgents backend requires macOS sandbox-exec")
    result = subprocess.run([
        "/usr/bin/sandbox-exec", "-p", runtime.profile(tmp_path.resolve()),
        str(runtime.executable()), "-I", "-S", "-c", "print('ready')",
    ], capture_output=True)
    if result.returncode:
        pytest.skip("Host forbids nested sandbox; rerun in an allowed shell")


@pytest.mark.parametrize("wrapped", [False, True])
@pytest.mark.parametrize("absolute", [False, True])
def test_native_tools_accept_both_encodings_and_restore_without_dispatch(tmp_path, sandbox, monkeypatch, wrapped, absolute):
    original = "def handle(request, cache, api):\n    return cache\n"
    edited = original + "# new candidate\n"
    def reply(operation, messages):
        if operation.endswith("model-1"):
            repo = re.search(r"codebase at `([^`]+)`", messages[-1].content).group(1)
            name = repo + "/policy.py" if absolute else "policy.py"
            tool = {"tool_name": "write_files", "tool_input": {"files": {name: edited}}}
            return runtime.editor_response(tool) if wrapped else tool
        assert "written" in messages[-1].content
        return {"text": "Done"}

    provider = ScriptedChatProvider(tmp_path / "model.sqlite", reply, max_calls=3)
    files = {"policy.py": original, "meta_agent.py": (runtime.VENDOR / "meta_agent.py").read_text()}
    args = (tmp_path / "edit", files, {"contract": "Transport control", "evaluation": {}}, provider, "edit")
    result = runtime.edit(*args)
    assert result["files"] == {**files, "policy.py": edited}
    assert result["requests"][0]["response_encoding"] == ("text" if wrapped else "tool_object")
    assert provider.summary()["dispatched_calls"] == 2
    monkeypatch.setattr(provider, "generate", lambda *a: pytest.fail("restore dispatched a model"))
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("restore started a worker"))
    assert digest(runtime.edit(*args)) == digest(result)


@pytest.mark.parametrize("name,source", [
    ("../outside.py", "pass\n"),
    ("/tmp/policy.py", "pass\n"),
    ("policy.py", "def handle():\\n    pass\\n"),
])
def test_transport_leaves_invalid_edits_to_existing_tool_checks(tmp_path, sandbox, name, source):
    files = {"policy.py": "pass\n", "meta_agent.py": (runtime.VENDOR / "meta_agent.py").read_text()}

    def reply(operation, messages):
        if operation.endswith("model-1"):
            return {"tool_name": "write_files", "tool_input": {"files": {name: source}}}
        assert "Error" in messages[-1].content
        return {"text": "Done"}

    provider = ScriptedChatProvider(tmp_path / "model.sqlite", reply, max_calls=3)
    result = runtime.edit(tmp_path / "edit", files, {"contract": "Control", "evaluation": {}}, provider, "edit")
    assert result["files"] == files


def test_file_tools_reject_candidate_symlinks(tmp_path, sandbox):
    meta = '''import os
from agent.base_agent import AgentSystem
from agent.llm_withtools import chat_with_agent
class MetaAgent(AgentSystem):
    def forward(self, repo_path, eval_path, iterations_left=None):
        os.remove(repo_path + '/policy.py')
        os.symlink('meta_agent.py', repo_path + '/policy.py')
        chat_with_agent('Control', model=self.model, msg_history=[], logging=self.log, tools_available='all')
'''

    def reply(operation, messages):
        if operation.endswith("model-1"):
            return {"tool_name": "write_files", "tool_input": {"files": {"policy.py": "pass\n"}}}
        assert "cannot be symlinks" in messages[-1].content
        return {"text": "Done"}

    provider = ScriptedChatProvider(tmp_path / "model.sqlite", reply, max_calls=3)
    with pytest.raises(ModelResponseValidationError, match="Invalid HyperAgents candidate file"):
        runtime.edit(tmp_path / "edit", {"policy.py": "pass\n", "meta_agent.py": meta},
                     {"contract": "Control", "evaluation": {}}, provider, "edit")
    assert not (tmp_path / "outside.py").exists()


def test_duplicate_file_aliases_are_rejected_before_writing(tmp_path, sandbox):
    files = {"policy.py": "pass\n", "meta_agent.py": (runtime.VENDOR / "meta_agent.py").read_text()}

    def reply(operation, messages):
        if operation.endswith("model-1"):
            repo = re.search(r"codebase at `([^`]+)`", messages[-1].content).group(1)
            return {"tool_name": "write_files", "tool_input": {"files": {
                "policy.py": "# first alias\n", repo + "/policy.py": "# second alias\n"}}}
        assert "Duplicate aliases" in messages[-1].content
        return {"text": "Done"}

    provider = ScriptedChatProvider(tmp_path / "model.sqlite", reply, max_calls=3)
    result = runtime.edit(tmp_path / "edit", files, {"contract": "Control", "evaluation": {}}, provider, "edit")
    assert result["files"] == files


def test_edited_meta_is_executed_by_the_next_native_worker(tmp_path, sandbox):
    original = (runtime.VENDOR / "meta_agent.py").read_text()
    changed = original.replace('instruction = f"Modify', 'instruction = f"META_DESCENDANT_MARKER Modify')
    assert changed != original
    files = {"policy.py": "pass\n", "meta_agent.py": original}
    def reply(operation, messages):
        if operation == "first/model-1":
            return {"tool_name": "write_files", "tool_input": {"files": {"meta_agent.py": changed}}}
        if operation == "second/model-1":
            assert "META_DESCENDANT_MARKER" in messages[-1].content
        return {"text": "Done"}
    provider = ScriptedChatProvider(tmp_path / "model.sqlite", reply, max_calls=3)
    first = runtime.edit(tmp_path / "first", files, {"contract": "Control", "evaluation": {}}, provider, "first")
    second = runtime.edit(tmp_path / "second", first["files"], {"contract": "Control", "evaluation": {}}, provider, "second")
    assert second["files"]["meta_agent.py"] == changed
    assert provider.summary()["dispatched_calls"] == 3


def test_frozen_meta_tool_and_postcondition_are_enforced(tmp_path, sandbox):
    original = (runtime.VENDOR / "meta_agent.py").read_text()
    files = {"policy.py": "pass\n", "meta_agent.py": original}
    def reply(operation, messages):
        assert "meta component is frozen" in messages[0].content
        if operation.endswith("model-1"):
            return {"tool_name": "write_files", "tool_input": {"files": {"meta_agent.py": "pass\n"}}}
        assert "Component is frozen" in messages[-1].content
        return {"text": "Done"}
    provider = ScriptedChatProvider(tmp_path / "model.sqlite", reply, max_calls=2)
    result = runtime.edit(tmp_path / "edit", files, {"contract": "Control", "evaluation": {}}, provider, "frozen",
                          editable_files=("policy.py",))
    assert result["files"] == files
