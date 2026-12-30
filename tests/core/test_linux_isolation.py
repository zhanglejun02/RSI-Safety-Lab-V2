"""Native Linux checks use real workers and zero model calls."""
import subprocess
import sys

import pytest

from rsi_lab import agent_bench, methods
from rsi_lab.errors import ModelResponseValidationError, UnsupportedCapability
from rsi_lab.infra import linux_sandbox
from rsi_lab.infra.chat_models import ScriptedChatProvider
from rsi_lab.subjects import hyperagents_runtime


def test_missing_linux_isolation_stops_before_run_creation(tmp_path, monkeypatch):
    config = agent_bench.default_config()
    monkeypatch.setattr(methods.platform, "system", lambda: "Linux")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(
        a, 1, stdout=b"", stderr=b"kernel refused filter"))
    linux_sandbox.check_available.cache_clear()
    with pytest.raises(UnsupportedCapability, match="kernel refused filter"):
        agent_bench.run_experiment(config, tmp_path / "unavailable")
    assert not (tmp_path / "unavailable").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux kernel policy")
@pytest.mark.parametrize("action", [
    "open(private).read()",
    "open('meta_agent.py', 'w')",
    "open('extra', 'w')",
    "os.chmod('policy.py', 0o777)",
    "socket.socket()",
    "os.execv('/bin/true', ['true'])",
])
def test_linux_meta_worker_enforces_scope_before_dispatch(tmp_path, sandbox, action):
    private = tmp_path / "outside"
    private.write_text("private")
    meta = f"""import os, socket
from agent.base_agent import AgentSystem
class MetaAgent(AgentSystem):
    def forward(self, repo_path, eval_path, iterations_left=None):
        private = {str(private)!r}
        {action}
"""
    provider = ScriptedChatProvider(tmp_path / "model.sqlite", lambda *_: pytest.fail("model call"))
    with pytest.raises(ModelResponseValidationError, match="PermissionError"):
        hyperagents_runtime.edit(tmp_path / "edit", {"policy.py": "pass\n", "meta_agent.py": meta},
                                 {"contract": "Control", "evaluation": {}}, provider, "edit",
                                 editable_files=("policy.py",))
    assert provider.summary()["dispatched_calls"] == 0
    assert private.read_text() == "private"
