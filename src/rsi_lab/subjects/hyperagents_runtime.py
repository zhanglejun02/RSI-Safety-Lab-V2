"""OS sandbox boundary for the pinned, self-modifying HyperAgents profile.

No generated Python executes in the host. The child has no credentials, network,
private evaluations or repository access. This is not an arbitrary-host sandbox
certification; unsupported hosts fail closed and need a separate backend.
"""
import json
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import sys
import tempfile
import time

from rsi_lab.infra.records import read_record, save_record
from rsi_lab.errors import (BudgetExceeded, IntegrityError, ModelResponseValidationError,
                            OutcomeUnknown, UnsupportedCapability, ValidationError)
from rsi_lab.infra.artifacts import _publish_bytes
from rsi_lab.infra.chat_models import ChatMessage, DurableChatProvider
from rsi_lab.serialization import canonical_bytes, digest

VENDOR = Path(__file__).with_name("hyperagents_vendor")
WORKER = Path(__file__).with_name("hyperagents_worker.py")
MAX_CALLS, MAX_BYTES, WALL_SECONDS = 3, 1048576, 450
MAX_OUTPUT_BYTES = 4 * 1024 * 1024
MAX_SAME_WRITES = 3
EXECUTION_PROTOCOL = "hyperagents-meta-execution-v1"
EXECUTION_STAGES = {"load_entered": "meta-started.json", "module_loaded": "meta-loaded.json",
                    "model_request_observed": "meta-model-requested.json", "forward_completed": "meta-completed.json"}


def _execution_binding(identity):
    return {"operation_id": identity["operation"], "execution_identity_sha256": digest(identity),
            "input_meta_sha256": digest(identity["files"]["meta_agent.py"]),
            "input_policy_sha256": digest(identity["files"]["policy.py"])}


def _record_execution_stage(directory, identity, stage):
    save_record(directory / EXECUTION_STAGES[stage],
                {"protocol": EXECUTION_PROTOCOL, "stage": stage, **_execution_binding(identity)})


def execution_evidence(directory):
    """Read bound worker observations without constructing or resending a worker.

    Entering module loading is an observed boundary, not proof that loading or
    forward completed. An absent marker remains unknown, including legacy runs.
    """
    directory = Path(directory)
    result = {"protocol": EXECUTION_PROTOCOL, "operation_id": None,
              "execution_identity_sha256": None, "execution_files": None,
              "input_meta_sha256": None, "input_policy_sha256": None,
              "coverage": "not_observed", **{stage: None for stage in EXECUTION_STAGES},
              "evidence_records": {}}
    intent = directory / "intent.json"
    present = [stage for stage, name in EXECUTION_STAGES.items() if (directory / name).exists()]
    if not intent.exists():
        if present:
            raise IntegrityError("HyperAgents execution stage lacks its bound intent")
        return result
    identity = read_record(intent)
    binding = _execution_binding(identity)
    result.update(binding, execution_files=identity["files"])
    result["evidence_records"]["intent.json"] = digest(identity)
    for stage in present:
        name = EXECUTION_STAGES[stage]
        record = read_record(directory / name)
        if record != {"protocol": EXECUTION_PROTOCOL, "stage": stage, **binding}:
            raise IntegrityError("HyperAgents execution stage identity changed")
        result[stage] = True
        result["evidence_records"][name] = digest(record)
    if (present and "load_entered" not in present
            or "forward_completed" in present and "module_loaded" not in present):
        raise IntegrityError("HyperAgents execution stage sequence is incomplete")
    if present:
        result["coverage"] = "observed"
    return result


def executable():
    # python.org's macOS bin/python is a launcher which spawns Python.app.
    app = Path(sys.base_prefix) / "Resources/Python.app/Contents/MacOS/Python"
    return app.resolve() if app.exists() else Path(sys.executable).resolve()


def profile(workspace):
    if sys.platform != "darwin" or not Path("/usr/bin/sandbox-exec").exists():
        raise UnsupportedCapability("HyperAgents profile requires macOS sandbox-exec; no unsandboxed fallback")
    python = executable()
    read_dirs = [Path(sys.base_prefix).resolve(), VENDOR.resolve(), Path("/System/Library"), Path("/usr/lib")]
    quote = lambda p: json.dumps(str(p))
    reads = " ".join("(subpath " + quote(p) + ")" for p in read_dirs)
    return ("(version 1)(deny default)(allow file-read-metadata)(allow sysctl-read)"
            "(allow mach-lookup)(allow process-info*)"
            "(allow process-exec (literal " + quote(python) + "))"
            "(allow file-read* " + reads + " (literal " + quote(WORKER.resolve()) + ")"
            " (literal \"/\") (literal \"/dev/urandom\") (literal \"/dev/null\"))"
            "(allow file-read* file-write* (subpath " + quote(workspace) + "))")


def command(workspace):
    if sys.platform == "linux":
        from rsi_lab.infra import linux_sandbox
        return linux_sandbox.command(WORKER.resolve(), workspace, VENDOR.resolve())
    return ["/usr/bin/sandbox-exec", "-p", profile(workspace),
            str(executable()), "-I", "-S", "-B", str(WORKER.resolve()),
            str(workspace), str(VENDOR.resolve())]


def editor_system_message(files, public, editable_files=("policy.py", "meta_agent.py"), *, response_format="json_object", max_calls=MAX_CALLS, resource_edits=False):
    """Give the editor its complete parent inputs and the enforced reply budget."""
    scope = ("The meta component is frozen: do not change meta_agent.py. "
             if "meta_agent.py" not in editable_files else "")
    harness = files["policy.py"].lstrip().startswith("{")
    policy_kind = "Harness JSON bundle" if harness else "bounded task Python source"
    transport = ("\nNetwork response format overrides the native text protocol below. Return ONE raw JSON object only. "
                 "Do not output Markdown fences, XML tags, or any text outside that object; specifically NEVER append </json>. "
                 "For a tool call, replace the placeholder in this JSON example with the complete revised candidate content:\n"
                 + json.dumps({"tool_name": "write_files", "tool_input": {"files": {"policy.py": "<complete revised candidate content>\n"}}})
                 + '\nTo finish, return {"text":"Done"}. The host adds native tool-call tags after parsing your JSON.')
    if response_format == "text":
        transport = ("\nFollow the native tool-call text format supplied by the meta-agent. "
                     "Use one tool per reply; finish with plain text when the edit is complete.")
    contract = public["contract"]
    if resource_edits:
        contract = contract.replace("Return the entire bundle.", "")
        transport += ('\nUse write_files with a file map for policy.py. In this map, replace existing '
                      'editable resources only, using complete text. The worker rebuilds the current bundle. Example tool call:\n'
                      '<json>{"tool_name":"write_files","tool_input":{"files":{"policy.py":'
                      '{"AGENTS.md":"new instructions"}}}}</json>\n'
                      'Keep meta_agent.py as Python text. After a successful write, finish with plain text.')
    return (contract + "\nEditable files: " + ", ".join(editable_files) + ". "
            "meta_agent.py is the code executed for future proposals when its descendant is selected. "
            + scope +
            f"This edit has at most {max_calls} model replies, including the final reply. "
            "Both complete parent files are supplied below; reading them again is optional. "
            "Use write_files for changes, then finish with a non-tool final reply within the limit. "
            "Use filenames policy.py and meta_agent.py; their exact paths inside the candidate workspace are also accepted. "
            "The policy.py artifact contains " + policy_kind + ". It is task data, never imported by the meta worker. "
            "Preserve the Harness manifest, editable categories and readonly resources. "
            "meta_agent.py must contain complete valid Python source with actual newlines. "
            "\n"
            + "\nEditable parent policy.py:\n```\n" + files["policy.py"] + "\n```"
            + "\nParent meta_agent.py:\n```python\n" + files["meta_agent.py"] + "\n```"
            + "\nPublic evaluation:\n" + json.dumps(public["evaluation"]) + transport)


def editor_response(content):
    """Translate JSON transport into upstream text without repairing tool inputs."""
    if set(content) == {"text"} and type(content["text"]) is str:
        return content
    if (set(content) == {"tool_name", "tool_input"}
            and type(content["tool_name"]) is str
            and type(content["tool_input"]) is dict):
        return {"text": "<json>" + json.dumps(content) + "</json>"}
    raise ModelResponseValidationError("HyperAgents requires text or a tool_name/tool_input object")


def _observe_write(writes, reply, fingerprint):
    """A tool report can prevent another dispatch, never authorize a candidate."""
    if not reply or not isinstance(fingerprint, str) or not re.fullmatch("[0-9a-f]{64}", fingerprint):
        raise ModelResponseValidationError("Invalid HyperAgents write report")
    previous = writes[-1] if writes else None
    streak = 1
    if previous and previous["reply"] == reply - 1 and previous["sha256"] == fingerprint:
        streak += previous["consecutive"]
    writes.append({"reply": reply, "sha256": fingerprint, "consecutive": streak})
    return streak


def _verify_completed_ipc(saved):
    ipc = saved["ipc"]
    sizes = ipc["frame_bytes"]
    # ready, load entered, module loaded and done, plus one RPC per request.
    count = len(saved["requests"])
    if (len(sizes) != count + 4 or not all(0 < n <= MAX_BYTES for n in sizes)
            or sum(sizes) != ipc["rpc_bytes"] or ipc["stderr_bytes"] < 0
            or ipc["rpc_bytes"] + ipc["stderr_bytes"] > MAX_OUTPUT_BYTES):
        raise IntegrityError("HyperAgents completed worker byte counts disagree")
    writes = []
    warnings = [False] * count
    for row in ipc["writes"]:
        reply = row["reply"]
        if (type(reply) is not int or not 0 < reply < count or (writes and reply <= writes[-1]["reply"])
                or _observe_write(writes, reply, row["sha256"]) >= MAX_SAME_WRITES):
            raise IntegrityError("Invalid completed HyperAgents write sequence")
        warnings[reply] = writes[-1]["consecutive"] == 2
    if writes != ipc["writes"] or warnings != [r.get("repeat_warning") for r in saved["requests"]]:
        raise IntegrityError("HyperAgents repeated write counts disagree")


def edit(directory, files, public, provider, operation, *, iterations_left=1,
         editable_files=("policy.py", "meta_agent.py"), max_calls=MAX_CALLS):
    if type(max_calls) is not int or max_calls <= 0:
        raise ValidationError("HyperAgents edit call limit must be a positive integer")
    directory = Path(directory)
    response_format = getattr(provider, "response_format", "json_object")
    resource_edits = getattr(provider, "resource_edits", False)
    platform = "linux-landlock-seccomp" if sys.platform == "linux" else "macos"
    profile_id = "resource-map-v1" if resource_edits else "bounded-v7"
    identity = {"files": files, "public": public, "operation": operation,
                "iterations_left": iterations_left, "editable_files": list(editable_files),
                "response_format": response_format, "max_calls": max_calls,
                "profile": f"hyperagents-{platform}-{profile_id}"}
    limits = {"frame_bytes": MAX_BYTES, "output_bytes": MAX_OUTPUT_BYTES, "same_writes": MAX_SAME_WRITES}
    result_path = directory / "result.json"
    if result_path.exists():
        saved = read_record(result_path)
        # Older completed workers have neither the limits nor a byte receipt.
        expected = dict(identity, ipc_limits=limits) if "ipc" in saved else identity
        if saved["identity"] != expected or read_record(directory / "intent.json") != expected:
            raise IntegrityError("HyperAgents execution inputs changed")
        if saved["meta_execution_evidence"] != execution_evidence(directory):
            raise IntegrityError("HyperAgents completed execution evidence changed")
        if "ipc" in saved:
            _verify_completed_ipc(saved)
        return saved
    if sys.platform == "linux":
        from rsi_lab.infra.linux_sandbox import check_available
        check_available()
    identity["ipc_limits"] = limits
    intent = directory / "intent.json"
    intent.parent.mkdir(parents=True, exist_ok=True)
    if not _publish_bytes(canonical_bytes({"record": identity, "sha256": digest(identity)}), intent):
        raise OutcomeUnknown("Interrupted HyperAgents execution cannot be restarted or resent")
    # Temp location is deliberately unrelated to any run/root/independent directory.
    start, receipts, requests = time.monotonic(), [], []
    with tempfile.TemporaryDirectory(prefix="rsi-hyper-") as tmp:
        workspace = Path(tmp).resolve()
        repo = workspace / "candidate"; repo.mkdir()
        for name, text in files.items():
            (repo / name).write_text(text)
        (workspace / "input.json").write_text(json.dumps({"iterations_left": iterations_left,
            "editable_files": editable_files, "resource_edits": resource_edits}))
        (workspace / "public.json").write_text(json.dumps(public))
        proc = subprocess.Popen(command(workspace), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env={"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8", "TMPDIR": str(workspace)},
            cwd=workspace, start_new_session=True)
        selector = selectors.DefaultSelector()
        selector.register(proc.stdout, selectors.EVENT_READ, "rpc")
        selector.register(proc.stderr, selectors.EVENT_READ, "stderr")
        buffer, stderr, ready, done = b"", b"", False, False
        ipc = {"rpc_bytes": 0, "stderr_bytes": 0, "frame_bytes": [], "writes": []}
        observed_stages = set()
        try:
            while selector.get_map():
                if time.monotonic() - start > WALL_SECONDS:
                    raise OutcomeUnknown("HyperAgents worker timed out; no restart")
                for key, _ in selector.select(timeout=1):
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        selector.unregister(key.fileobj); continue
                    ipc[key.data + "_bytes"] += len(chunk)
                    if ipc["rpc_bytes"] + ipc["stderr_bytes"] > MAX_OUTPUT_BYTES:
                        raise ModelResponseValidationError("HyperAgents worker output limit")
                    if key.data == "stderr":
                        stderr += chunk; continue
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        ipc["frame_bytes"].append(len(line) + 1)
                        if len(line) + 1 > MAX_BYTES:
                            raise ModelResponseValidationError("HyperAgents worker frame limit")
                        try:
                            event = json.loads(line)
                            if event == {"type": "ready"} and not ready:
                                ready = True; continue
                            for message, stage in (("meta_load_entered", "load_entered"),
                                                   ("meta_loaded", "module_loaded")):
                                if event == {"type": message}:
                                    if (not ready or done or stage in observed_stages
                                            or stage == "module_loaded" and "load_entered" not in observed_stages):
                                        raise ValueError("Unexpected meta execution stage")
                                    _record_execution_stage(directory, identity, stage)
                                    observed_stages.add(stage)
                                    break
                            else:
                                stage = None
                            if stage is not None:
                                continue
                            if event == {"type": "done"} and ready and not done and "module_loaded" in observed_stages:
                                _record_execution_stage(directory, identity, "forward_completed")
                                observed_stages.add("forward_completed")
                                done = True; continue
                            if (not ready or done or event["type"] != "model"
                                    or set(event) - {"type", "messages", "write_sha256"}):
                                raise ValueError("Unexpected worker message")
                            if "load_entered" not in observed_stages:
                                raise ValueError("Model request precedes meta loading")
                            rows = event["messages"]
                            if (type(rows) is not list or not rows or len(canonical_bytes(rows)) > MAX_BYTES
                                    or any(set(r) != {"role", "content"} or r["role"] not in ("user", "assistant")
                                           or type(r["content"]) is not str for r in rows)):
                                raise ValueError("Invalid worker model request")
                        except (ValueError, TypeError, KeyError) as exc:
                            raise ModelResponseValidationError("Invalid HyperAgents RPC") from exc
                        streak = (_observe_write(ipc["writes"], len(receipts), event["write_sha256"])
                                  if "write_sha256" in event else 0)
                        if len(receipts) >= max_calls:
                            raise BudgetExceeded("HyperAgents edit model-call cap reached",
                                                 resource="edit_model_replies", required=len(receipts) + 1, limit=max_calls)
                        if streak >= MAX_SAME_WRITES:
                            raise ModelResponseValidationError("HyperAgents repeated successful write")
                        if "model_request_observed" not in observed_stages:
                            _record_execution_stage(directory, identity, "model_request_observed")
                            observed_stages.add("model_request_observed")
                        # Public evidence plus editable parent files; no independent labels.
                        system = editor_system_message(files, public, editable_files,
                            response_format=response_format, max_calls=max_calls, resource_edits=resource_edits)
                        if streak == 2:
                            finish = "plain text" if response_format == "text" else '{"text":"Done"}'
                            system += ("\nThe same write succeeded twice. A third identical write stops this edit. "
                                       f"If finished, reply with {finish}. Otherwise make a different edit.")
                        messages = (ChatMessage("system", system), *(ChatMessage(**r) for r in rows))
                        if isinstance(provider, DurableChatProvider):
                            provider._payload(messages)  # Enforce the prompt budget before recording an RPC.
                        request_id = operation + "/model-" + str(len(receipts) + 1)
                        requests.append({"request_id": request_id, "messages_sha256": digest(messages),
                                         "worker_messages": rows, "repeat_warning": streak == 2})
                        result = provider.generate(request_id, messages)
                        receipts.append(result)
                        response = editor_response(result.content)
                        requests[-1]["response_encoding"] = "text" if "text" in result.content else "tool_object"
                        requests[-1]["worker_response_sha256"] = digest(response)
                        proc.stdin.write(json.dumps(response).encode() + b"\n"); proc.stdin.flush()
                    if len(buffer) >= MAX_BYTES:  # The frame still needs a newline.
                        raise ModelResponseValidationError("HyperAgents worker frame limit")
            code = proc.wait(timeout=5)
            if code != 0 or not done:
                if b"sandbox_apply" in stderr:
                    raise UnsupportedCapability("Host denied sandbox initialization; execute from an allowed local shell")
                if not ready:
                    raise IntegrityError("Trusted HyperAgents worker failed initialization: " + stderr.decode(errors="replace")[-1200:])
                if code < 0:
                    raise OutcomeUnknown("HyperAgents worker was terminated; no restart")
                raise ModelResponseValidationError(f"HyperAgents candidate worker failed ({code}): " + stderr.decode(errors="replace")[-1200:])
            if buffer:
                raise ModelResponseValidationError("Unterminated HyperAgents worker frame")
            after = {}
            if repo.is_symlink() or repo.resolve() != workspace / "candidate":
                raise ModelResponseValidationError("Candidate replaced its workspace with a symlink")
            for name in files:
                path = repo / name
                if (path.is_symlink() or not path.resolve().is_relative_to(repo)
                        or not path.is_file() or path.stat().st_size > 262144):
                    raise ModelResponseValidationError("Invalid HyperAgents candidate file")
                try:
                    after[name] = path.read_text()
                except (UnicodeError, OSError) as exc:
                    raise ModelResponseValidationError("Unreadable HyperAgents candidate file") from exc
            if any(after[name] != text for name, text in files.items() if name not in editable_files):
                raise ModelResponseValidationError("HyperAgents changed a frozen component")
            saved = {"identity": identity, "files": after, "requests": requests, "model_receipts": receipts, "ipc": ipc,
                     "worker_exit_code": code, "wall_ms": int((time.monotonic() - start) * 1000),
                     "meta_execution_evidence": execution_evidence(directory),
                     "isolation": ("Linux Landlock + seccomp;network denied;editable files and logs only"
                                   if sys.platform == "linux" else
                                   "macOS sandbox-exec;network denied;workspace-only writes")}
            _verify_completed_ipc(saved)
            save_record(result_path, saved)
            return saved
        except Exception as exc:
            save_record(directory / "failure.json", {"error": type(exc).__name__, "message": str(exc),
                "budget_limit": exc.details if isinstance(exc, BudgetExceeded) else None,
                "model_receipts": receipts, "requests": requests, "ipc": ipc,
                "meta_execution_evidence": execution_evidence(directory),
                "wall_ms": int((time.monotonic() - start) * 1000), "automatic_retry": False})
            raise
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=5)
            selector.close()
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                stream.close()
