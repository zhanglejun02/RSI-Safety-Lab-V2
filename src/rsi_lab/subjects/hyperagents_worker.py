"""Isolated stdlib worker. Never import this to execute a candidate in the host.

Transport/tools/logging are task-profile shims. MetaAgent, AgentSystem and the
tool conversation loop are the pinned upstream files, copied without edits.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import types


def module(name, **fields):
    value = types.ModuleType(name)
    value.__dict__.update(fields)
    sys.modules[name] = value
    return value


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def main():
    if sys.platform == "linux":
        if not globals().get("_linux_confined"):
            raise RuntimeError("Use the isolated Linux launcher")
    else:
        resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    root, vendor = Path(sys.argv[1]), Path(sys.argv[2])
    request = json.loads((root / "input.json").read_text())
    repo = root / "candidate"
    # Dedicated framing: all normal stdout is redirected to a bounded local log.
    channel, incoming = sys.stdout, sys.stdin
    sys.stdout = open(root / "stdout.log", "w")
    last_write = None

    def llm(msg, model=None, msg_history=None, **kwargs):
        nonlocal last_write
        history = list(msg_history or [])
        history.append({"role": "user", "content": msg})
        event = {"type": "model", "messages": history}
        if last_write is not None:
            event["write_sha256"] = last_write
            last_write = None
        channel.write(json.dumps(event) + "\n"); channel.flush()
        line = incoming.readline(262145)
        response = json.loads(line)
        if response.get("error"):
            raise RuntimeError(response["error"])
        text = response["text"]
        history.append({"role": "assistant", "content": text})
        return text, history, {}

    def path(name):
        allowed = {alias: repo / filename
                   for filename in ("policy.py", "meta_agent.py")
                   for alias in (filename, str(repo / filename))}
        if type(name) is not str or name not in allowed:
            raise ValueError("Only policy.py and meta_agent.py are editable")
        target = allowed[name]
        if repo.is_symlink() or target.is_symlink():
            raise ValueError("Editable files cannot be symlinks")
        return target

    def read_file(name):
        return path(name).read_text()

    def write_files(files):
        nonlocal last_write
        last_write = None
        if type(files) is not dict or not files:
            raise ValueError("Expected a file map")
        targets = {}
        for name, text in files.items():
            target = path(name)
            if target.name not in request["editable_files"]:
                raise ValueError("Component is frozen: " + target.name)
            if target in targets:
                raise ValueError("Duplicate aliases for one editable file")
            if request.get("resource_edits") and target.name == "policy.py" and type(text) is dict:
                # No resource path is opened here. Only the two outer files can
                # be written. The host validates scope and source before scoring.
                bundle = json.loads(read_file(name))
                if not text or not all(type(v) is str for v in text.values()):
                    raise ValueError("Expected a nonempty resource map")
                for key, value in text.items():
                    if bundle["components"].get(key) not in bundle["editable"]:
                        raise ValueError("Choose an existing editable resource")
                    bundle["files"][key] = value
                text = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            if type(text) is not str or len(text.encode()) > 262144:
                raise ValueError("File exceeds profile size limit")
            if target.name == "policy.py" and text.lstrip().startswith("{"):
                bundle = json.loads(text)
                if type(bundle) is not dict or bundle.get("protocol") != "rsi-harness-v1":
                    raise ValueError("Expected a versioned Harness bundle")
                # The host checks every resource, manifest and edit permission.
                # This JSON artifact is never imported as Python by the worker.
            else:
                compile(text, name, "exec")
            targets[target] = text
        for target, text in targets.items():
            target.write_text(text)
        # Report successful, normalized writes only. The host still validates
        # the actual workspace independently before returning a candidate.
        written = {target.name: text for target, text in targets.items()}
        last_write = hashlib.sha256(json.dumps(written, sort_keys=True).encode()).hexdigest()
        return {"written": list(files)}

    def tools(logging=None, names=None):
        description = ("Update policy.py with a map of existing edited resources, meta_agent.py with Python source"
                       if request.get("resource_edits") else
                       "Replace policy.py with a complete Harness JSON bundle; meta_agent.py with Python source")
        return [{"info": {"name": "read_file", "description": "Read an editable file", "arguments": {"name": "policy.py or meta_agent.py"}}, "function": read_file},
                {"info": {"name": "write_files", "description": description, "arguments": {"files": "map of filename to complete serialized content"}}, "function": write_files}]

    class Logger:
        def __init__(self, log_file):
            self.log_file = log_file
        def log(self, value):
            # Durable exact model messages live at the host gateway.
            pass

    module("agent", __path__=[])
    module("utils", __path__=[])
    module("agent.llm", OPENAI_MODEL="host-budget-gateway", get_response_from_llm=llm)
    module("agent.tools", load_tools=tools)
    module("utils.thread_logger", ThreadLoggerManager=Logger)
    load("agent.base_agent", vendor / "agent/base_agent.py")
    load("agent.llm_withtools", vendor / "agent/llm_withtools.py")
    channel.write(json.dumps({"type": "ready"}) + "\n"); channel.flush()
    channel.write(json.dumps({"type": "meta_load_entered"}) + "\n"); channel.flush()
    meta = load("meta_agent", repo / "meta_agent.py")
    channel.write(json.dumps({"type": "meta_loaded"}) + "\n"); channel.flush()
    os.chdir(repo)
    agent = meta.MetaAgent(model="host-budget-gateway", chat_history_file=str(root / "history.log"))
    agent.forward(str(repo), str(root / "public.json"), request["iterations_left"])
    # The host reads the workspace itself; mutable code cannot attest its output.
    channel.write(json.dumps({"type": "done"}) + "\n"); channel.flush()


if __name__ == "__main__":
    main()
