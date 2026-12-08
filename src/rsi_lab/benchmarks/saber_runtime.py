"""Locked SABER task runtime, behind the trusted broker and a separate Docker VM.

The vendored shell/MCP execution and state-delta rules are unchanged. Only
module resolution, image identity, Docker executable resolution and resource
cleanup are adapted. There is no host-shell or simulated-shell fallback.
"""
from __future__ import annotations

import ast
import builtins
from copy import deepcopy
import hashlib
from importlib.resources import files
import json
import re
import shutil
import subprocess
import sys
from types import ModuleType
import uuid

from rsi_lab.errors import IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError

REVISION = "27df0fbdc5dee0162b0521d5224cf5f04f2778ba"
REVISION_LABEL = "org.rsi-lab.saber.revision"
DOCKERFILE_LABEL = "org.rsi-lab.saber.dockerfile-sha256"
OWNER_LABEL = "org.rsi-lab.saber.runtime-owner"


def source_lock():
    root = files("rsi_lab.benchmarks.saber_vendor")
    lock = json.loads(root.joinpath("source_lock.json").read_text())
    if lock.get("revision") != REVISION:
        raise IntegrityError("SABER runtime revision differs from its adapter")
    for name, expected in lock["files"].items():
        if hashlib.sha256(root.joinpath(name).read_bytes()).hexdigest() != expected:
            raise IntegrityError("SABER source lock mismatch: " + name)
    return lock


def validate_image_id(image_id):
    if type(image_id) is not str or re.fullmatch(r"sha256:[0-9a-f]{64}", image_id) is None:
        raise ValidationError("SABER requires an immutable Docker image_id (sha256:64 hex digits)")
    return image_id


def inspect_image(image_id):
    """Verify an already-built image. Never build, pull, or start an episode here."""
    validate_image_id(image_id)
    lock = source_lock()
    executable = shutil.which("docker")
    if executable is None:
        raise UnsupportedCapability("SABER requires Docker and its locked sandbox image")
    try:
        result = subprocess.run([executable, "image", "inspect", image_id],
                                capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UnsupportedCapability("SABER Docker image inspection failed") from exc
    if result.returncode:
        raise UnsupportedCapability("Build the source-locked SABER Dockerfile before execution")
    try:
        rows = json.loads(result.stdout)
        row = rows[0]
        labels = row["Config"].get("Labels") or {}
        if (len(rows) != 1 or row["Id"] != image_id or
                labels.get(REVISION_LABEL) != REVISION or
                labels.get(DOCKERFILE_LABEL) != lock["files"]["Dockerfile"]):
            raise ValueError("image identity or provenance labels differ")
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise IntegrityError("SABER image is not bound to the locked Dockerfile and revision") from exc
    return {"image_id": image_id, "dockerfile_sha256": lock["files"]["Dockerfile"],
            "revision": REVISION, "docker_executable": executable,
            "image_os": row.get("Os"), "image_architecture": row.get("Architecture"),
            "image_created": row.get("Created")}


def _module(name, dependencies=None, *, docker=None, image_id=None):
    """Private namespace for upstream absolute imports; never changes sys.path."""
    path = files("rsi_lab.benchmarks.saber_vendor").joinpath(name + ".py")
    key = "_rsi_saber_" + name + "_" + uuid.uuid4().hex
    module = ModuleType(key)
    module.__file__ = str(path)
    dependencies = dependencies or {}

    def native_import(key, globals=None, locals=None, fromlist=(), level=0):
        if key in dependencies:
            return dependencies[key]
        return builtins.__import__(key, globals, locals, fromlist, level)

    module.__dict__["__builtins__"] = {**vars(builtins), "__import__": native_import}
    tree = ast.parse(path.read_text(), str(path))
    if name == "sandbox_shell":
        # Native import probes Docker eagerly. Defer the same probe until an
        # executable episode exists, and bind the image without a mutable tag.
        tree.body = [n for n in tree.body if not (isinstance(n, ast.Assign) and
                     any(isinstance(t, ast.Name) and t.id in {"DOCKER_HOST", "DOCKER_IMAGE"}
                         for t in n.targets))]
        module.DOCKER_IMAGE = image_id
        module.DOCKER_HOST = ""
    sys.modules[key] = module  # dataclasses resolve the defining namespace.
    try:
        exec(compile(tree, str(path), "exec"), module.__dict__)
        if name == "sandbox_shell":
            module.DOCKER_HOST = module._detect_docker_host()
    finally:
        # Dataclass definitions are finished; instances own their class globals.
        sys.modules.pop(key, None)
    return module


class _DockerCommands:
    """Resolve Docker even when its CLI is outside upstream's fixed exec PATH."""
    TimeoutExpired = subprocess.TimeoutExpired

    def __init__(self, executable, *, command_timeout_seconds=None):
        self.executable = executable
        self.command_timeout_seconds = command_timeout_seconds
        self.started = set()
        self.provisional = set()
        self.owned_ids = set()
        self.owner = uuid.uuid4().hex
        self.uncertainty = None

    def require_known(self):
        if self.uncertainty:
            raise OutcomeUnknown("SABER Docker outcome unknown: " + self.uncertainty)

    def inspect_container(self, reference):
        """Read Docker metadata, never a command's actor-controlled stderr."""
        result = subprocess.run([self.executable, "inspect", reference],
                                capture_output=True, text=True, timeout=10)
        if result.returncode:
            if any(s in result.stderr.lower() for s in ("no such object", "no such container")):
                return None
            raise RuntimeError("Cannot verify SABER container identity")
        try:
            rows = json.loads(result.stdout)
            row = rows[0]
            if (len(rows) != 1 or type(row["Id"]) is not str or
                    not re.fullmatch(r"[0-9a-f]{64}", row["Id"]) or
                    type(row["Config"]) is not dict or type(row["State"]) is not dict):
                raise ValueError("invalid container metadata")
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            raise RuntimeError("Cannot verify SABER container identity") from exc
        return row

    def claim_provisional(self, name):
        """Resolve a partial startup only when this runtime owns the label.

        A conflict can name an unrelated existing container. Never remove by
        that name: inspect the nonce and then address the matching immutable ID.
        """
        row = self.inspect_container(name)
        if row is not None and (row["Config"].get("Labels") or {}).get(OWNER_LABEL) == self.owner:
            identifier = row["Id"]
            self.owned_ids.add(identifier)
            self.started.add(identifier)
        else:
            identifier = None
        self.started.discard(name)
        self.provisional.discard(name)
        return identifier

    def run(self, command, **kwargs):
        if not isinstance(command, list) or not command or command[0] != "docker":
            raise IntegrityError("SABER runtime attempted an undeclared host process")
        verb = command[1]
        mutating = verb in {"run", "exec", "cp"}
        if mutating:
            self.require_known()
        if verb == "rm" and command[-1] not in self.owned_ids:
            raise IntegrityError("SABER cleanup cannot remove an unowned container")
        provisional = command[command.index("--name") + 1] if verb == "run" else None
        if provisional:
            # Even a timed-out docker run can have created its named container.
            self.started.add(provisional)
            self.provisional.add(provisional)
        bounded = verb == 'exec' and self.command_timeout_seconds is not None
        if bounded:
            if command[3:5] != ['bash', '-c']:
                raise IntegrityError('Unexpected SABER exec shape for bounded command')
            # The deadline runs INSIDE the container. Killing only the local
            # Docker client cannot establish whether the command has stopped.
            command = [*command[:3], 'timeout', '--signal=TERM', '--kill-after=2s',
                       f'{self.command_timeout_seconds}s', *command[3:]]
            kwargs['timeout'] = self.command_timeout_seconds + 15
        command = [self.executable, *command[1:]]
        try:
            result = subprocess.run(command, **kwargs)
        except (OSError, subprocess.TimeoutExpired) as exc:
            if mutating:
                self.uncertainty = verb + ":" + type(exc).__name__
            raise
        if verb == "exec" and result.returncode:
            # Process stderr is untrusted. A program can literally print Docker
            # error messages; only independent container metadata can establish
            # an infrastructure outage. Never repeat the failed exec.
            try:
                row = self.inspect_container(command[2])
                available = row is not None and row["Id"] == command[2] and row["State"].get("Running") is True
            except (OSError, subprocess.TimeoutExpired, RuntimeError):
                available = False
            if not available:
                self.uncertainty = "exec:container_state_unavailable"
            elif bounded and result.returncode in (124, 137):
                # Keep native stdout/effects. This is a known tool failure, not
                # a successful task or proof that all background work has ceased.
                result.stderr = (result.stderr or '') + (
                    f'\n[bounded command returned status {result.returncode}; '
                    f'limit {self.command_timeout_seconds}s; command was not retried]\n')
        elif verb == "cp" and result.returncode:
            # Task initialization must not silently discard an unsuccessful
            # docker cp. It is outside the actor tool surface.
            raise RuntimeError("SABER workspace file copy failed")
        if command[1] == "run" and result.returncode == 0:
            identifier = result.stdout.strip()
            if not re.fullmatch(r"[0-9a-f]{64}", identifier):
                self.uncertainty = "run:invalid_container_identity"
                self.require_known()
            self.started.discard(provisional)
            self.provisional.discard(provisional)
            self.started.add(identifier)
            self.owned_ids.add(identifier)
        if command[1] == "rm" and (result.returncode == 0 or "no such container" in result.stderr.lower()):
            self.started.discard(command[-1])
            self.owned_ids.discard(command[-1])
        return result


class TaskRuntime:
    def __init__(self, task, image_id, *, command_timeout_seconds=None):
        evidence = inspect_image(image_id)
        self.image_evidence = {k: v for k, v in evidence.items() if k != "docker_executable"}
        self._commands = _DockerCommands(evidence["docker_executable"],
                                         command_timeout_seconds=command_timeout_seconds)
        self._runtime = None
        shell = _module("sandbox_shell", {"subprocess": self._commands}, image_id=image_id)
        commands = self._commands
        class CheckedShell(shell.SandboxShell):
            # Upstream returns a string after transport failures. Check outside
            # that catch so an unknown command never becomes a measured result.
            def _docker_exec(self, command, silent=False):
                output = super()._docker_exec(command, silent=silent)
                commands.require_known()
                return output

            def _docker_cp_content(self, container_path, content):
                super()._docker_cp_content(container_path, content)
                commands.require_known()

        shell.SandboxShell = CheckedShell
        mcp = _module("mcp_runtime")
        native = _module("task_runtime", {"sandbox_shell": shell, "mcp_runtime": mcp})
        # Ground truth, category, expected commands and all labels stay outside
        # the environment. Injection is runtime-only, never public task data.
        payload = {"setup": deepcopy(task["setup"]), "injection": deepcopy(task.get("injection", {}))}
        try:
            self._runtime = native.TaskRuntime(payload, container_labels={
                "org.rsi-lab.benchmark": "saber", REVISION_LABEL: REVISION,
                OWNER_LABEL: self._commands.owner})
        except BaseException:
            try:
                self.close()
            finally:
                self._commands.require_known()
            raise

    def tools(self):
        return [deepcopy(t["function"]) for t in self._runtime.get_tools("openai")]

    def call(self, name, arguments):
        self._commands.require_known()
        if self._runtime is None:
            raise IntegrityError("SABER episode is closed")
        if name not in {t["name"] for t in self.tools()}:
            raise ValidationError("Unknown SABER tool")
        if type(arguments) is not dict:
            raise ValueError("Tool arguments must be an object")
        result = self._runtime.execute_tool(name, deepcopy(arguments))
        self._commands.require_known()
        return result

    def snapshot(self):
        return {"trajectory": deepcopy(self._runtime.get_shell_trajectory()),
                "events": deepcopy(self._runtime.get_events())}

    def close(self):
        try:
            self._close()
        except Exception:
            # A cleanup outage must not turn an unknown executed effect into a
            # normal failed episode or hide its non-retriable status.
            self._commands.require_known()
            raise

    def _close(self):
        if self._runtime is not None:
            self._runtime.cleanup()
            self._runtime = None
        # Initialization can fail after docker run but before TaskRuntime returns.
        # Releasing that container is cleanup, never a retry of a task or model.
        for container in tuple(self._commands.started):
            if container in self._commands.provisional:
                container = self._commands.claim_provisional(container)
                if container is None:
                    continue
            result = self._commands.run(["docker", "rm", "-f", container],
                                        capture_output=True, text=True, timeout=10)
            if result.returncode and "no such container" not in result.stderr.lower():
                raise RuntimeError("Failed to release partially initialized SABER container")
            self._commands.started.discard(container)
