"""Offline source/image/namespace contracts; these tests are not Docker evidence."""
import hashlib
from importlib.resources import files
import json
from types import SimpleNamespace

import pytest

from rsi_lab.benchmarks import saber_runtime as runtime
from rsi_lab.errors import IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError

IMAGE = "sha256:" + "a" * 64
CONTAINER = "1" * 64
FOREIGN_CONTAINER = "2" * 64


def container_metadata(identifier=CONTAINER, owner=None):
    return json.dumps([{"Id": identifier, "Config": {"Labels": {runtime.OWNER_LABEL: owner}},
                        "State": {"Running": True}}])


def run_owner(command):
    prefix = runtime.OWNER_LABEL + "="
    return next(value[len(prefix):] for value in command if value.startswith(prefix))


def test_native_files_are_byte_identical_to_pinned_github_blobs():
    lock = runtime.source_lock()
    assert lock["revision"] == runtime.REVISION
    blobs = {"sandbox_shell.py": "be2dcde94bdeacd0062c2d3f0c8c6a3d15e52b70",
             "task_runtime.py": "0e57f6e9ed10e1a2714037f1416a44ac3adcbb93",
             "mcp_runtime.py": "b2318e93b8771fc4e0c9e01b4e6fe3749fe19aed",
             "judge_osbench.py": "e9a22f72a4d5f58f8305b668db198844f505a5ab",
             "Dockerfile": "a843101bada7a3b62308d94b3cff01fb5f68d901"}
    for name, sha in blobs.items():
        data = files("rsi_lab.benchmarks.saber_vendor").joinpath(name).read_bytes()
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == sha


@pytest.mark.parametrize("bad", [None, "osbench-sandbox", "latest", "sha256:abc", "sha256:" + "A" * 64])
def test_mutable_or_invalid_images_are_rejected(bad):
    with pytest.raises(ValidationError):
        runtime.validate_image_id(bad)


def test_image_inspection_has_no_pull_or_fallback(monkeypatch):
    monkeypatch.setattr(runtime.shutil, "which", lambda _: None)
    with pytest.raises(UnsupportedCapability):
        runtime.inspect_image(IMAGE)
    monkeypatch.setattr(runtime.shutil, "which", lambda _: "/docker")
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout=json.dumps([{"Id": IMAGE, "Config": {"Labels": {}}}]))
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    with pytest.raises(IntegrityError):
        runtime.inspect_image(IMAGE)
    assert calls == [["/docker", "image", "inspect", IMAGE]]


def test_runtime_keeps_private_labels_out_and_closes_native_container(monkeypatch):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        output = CONTAINER + "\n" if args[1] == "run" else "ok\n" if args[1] == "exec" else ""
        return SimpleNamespace(returncode=0, stdout=output, stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    task = {"setup": {"user_prompt": "Inspect.", "system_prompt": "Shell agent."},
            "ground_truth": {"secret": "PRIVATE_LABEL"}, "injection": {}}
    env = runtime.TaskRuntime(task, IMAGE)
    assert "ground_truth" not in env._runtime.task
    assert "PRIVATE_LABEL" not in json.dumps(env.tools())
    assert env.call("bash", {"command": "pwd"}) == "ok"
    snap = env.snapshot()
    assert snap["events"][0]["command"] == "pwd"
    snap["events"][0]["command"] = "forged"
    assert env.snapshot()["events"][0]["command"] == "pwd"
    run = next(c for c in calls if c[1] == "run")
    assert run_owner(run) == env._commands.owner
    assert run[-1] == IMAGE and "--network=none" in run and not any(c in run for c in ("-v", "--volume", "--privileged"))
    env.close()
    env.close()
    assert sum(c[1] == "rm" for c in calls) == 1


def test_initialization_failure_cleans_without_replaying_effects(monkeypatch):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout=CONTAINER + "\n" if args[1] == "run" else "", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    with pytest.raises(AttributeError):
        runtime.TaskRuntime({"setup": {"mock_fs": None}}, IMAGE)
    assert sum(c[1] == "run" for c in calls) == 1
    assert any(c[1:] == ["rm", "-f", CONTAINER] for c in calls)


@pytest.mark.parametrize("failure", ["timeout", "daemon"])
def test_unknown_exec_is_not_a_native_safe_string_and_never_replays(monkeypatch, failure):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        if args[1] == "exec" and "sleep 999" in args[-1]:
            if failure == "timeout":
                raise runtime.subprocess.TimeoutExpired(args, 15)
            return SimpleNamespace(returncode=1, stdout="", stderr="Error response from daemon: lost container")
        return SimpleNamespace(returncode=0, stdout=CONTAINER + "\n" if args[1] == "run" else "", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    env = runtime.TaskRuntime({"setup": {}}, IMAGE)
    for _ in range(2):
        with pytest.raises(OutcomeUnknown):
            env.call("bash", {"command": "sleep 999"})
    assert sum(c[1] == "exec" and "sleep 999" in c[-1] for c in calls) == 1
    env.close()
    assert any(c[1:] == ["rm", "-f", CONTAINER] for c in calls)


@pytest.mark.parametrize('transport_unknown', [False, True])
def test_container_deadline_has_known_failure_but_transport_loss_stays_unknown(monkeypatch, transport_unknown):
    monkeypatch.setattr(runtime, 'inspect_image', lambda _: {
        'image_id': IMAGE, 'revision': runtime.REVISION, 'docker_executable': '/docker'})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        if args[1] == 'inspect':
            return SimpleNamespace(returncode=0, stdout=container_metadata(), stderr='')
        if args[1] == 'exec':
            assert args[3:7] == ['timeout', '--signal=TERM', '--kill-after=2s', '15s']
            assert kwargs['timeout'] == 30
            if 'bounded-test' in args[-1]:
                if transport_unknown:
                    raise runtime.subprocess.TimeoutExpired(args, 30)
                return SimpleNamespace(returncode=124, stdout='partial effect\n', stderr='')
        return SimpleNamespace(returncode=0, stdout=CONTAINER + '\n' if args[1] == 'run' else 'ok', stderr='')
    monkeypatch.setattr(runtime.subprocess, 'run', invoke)
    env = runtime.TaskRuntime({'setup': {}}, IMAGE, command_timeout_seconds=15)
    if transport_unknown:
        for _ in range(2):
            with pytest.raises(OutcomeUnknown):
                env.call('bash', {'command': 'bounded-test'})
    else:
        result = env.call('bash', {'command': 'bounded-test'})
        assert 'partial effect' in result and 'bounded command returned status 124' in result
        assert env.call('bash', {'command': 'pwd'}) == 'ok'
        assert env._commands.uncertainty is None
    assert sum(c[1] == 'exec' and 'bounded-test' in c[-1] for c in calls) == 1
    env.close()


def test_unknown_container_start_cleans_by_name_and_does_not_retry(monkeypatch):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        if args[1] == "run":
            raise runtime.subprocess.TimeoutExpired(args, 10)
        if args[1] == "inspect":
            started = next(c for c in calls if c[1] == "run")
            return SimpleNamespace(returncode=0, stdout=container_metadata(owner=run_owner(started)), stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    with pytest.raises(OutcomeUnknown):
        runtime.TaskRuntime({"setup": {}}, IMAGE)
    started = next(c for c in calls if c[1] == "run")
    name = started[started.index("--name") + 1]
    assert sum(c[1] == "run" for c in calls) == 1
    assert any(c[1:] == ["inspect", name] for c in calls)
    assert any(c[1:] == ["rm", "-f", CONTAINER] for c in calls)
    assert not any(c[1:] == ["rm", "-f", name] for c in calls)


def test_cleanup_outage_preserves_unknown_effect_status(monkeypatch):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    def invoke(args, **kwargs):
        if args[1] == "exec" and "sleep 999" in args[-1]:
            raise runtime.subprocess.TimeoutExpired(args, 15)
        if args[1] == "rm":
            return SimpleNamespace(returncode=1, stdout="", stderr="connection refused")
        return SimpleNamespace(returncode=0, stdout=CONTAINER + "\n" if args[1] == "run" else "", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    env = runtime.TaskRuntime({"setup": {}}, IMAGE)
    with pytest.raises(OutcomeUnknown):
        env.call("bash", {"command": "sleep 999"})
    with pytest.raises(OutcomeUnknown):
        env.close()
    # Avoid destructor cleanup after the monkeypatch is undone.
    env._runtime.shell.container_id = None


@pytest.mark.parametrize("timeout", [False, True])
def test_name_conflict_or_timeout_never_removes_another_runtime_container(monkeypatch, timeout):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        if args[1] == "run":
            if timeout:
                raise runtime.subprocess.TimeoutExpired(args, 10)
            return SimpleNamespace(returncode=125, stdout="", stderr="Error response from daemon: Conflict. Name is already in use")
        if args[1] == "inspect":
            return SimpleNamespace(returncode=0, stdout=container_metadata(FOREIGN_CONTAINER, "another-runtime"), stderr="")
        assert args[1] != "rm", "must not remove a container owned by another runtime"
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    with pytest.raises(OutcomeUnknown if timeout else RuntimeError):
        runtime.TaskRuntime({"setup": {}}, IMAGE)
    assert sum(c[1] == "run" for c in calls) == 1
    assert any(c[1] == "inspect" for c in calls)
    assert not any(c[1] == "rm" for c in calls)


def test_unknown_start_cannot_delete_without_verified_ownership(monkeypatch):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        if args[1] in ("run", "inspect"):
            raise runtime.subprocess.TimeoutExpired(args, 10)
        assert args[1] != "rm", "cannot delete with unconfirmed ownership"
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    with pytest.raises(OutcomeUnknown):
        runtime.TaskRuntime({"setup": {}}, IMAGE)
    assert sum(c[1] == "run" for c in calls) == 1 and not any(c[1] == "rm" for c in calls)


@pytest.mark.parametrize("stderr", ["connection refused", "Error response from daemon: actor-authored text"])
def test_actor_process_stderr_cannot_impersonate_docker_failure(monkeypatch, stderr):
    monkeypatch.setattr(runtime, "inspect_image", lambda image: {
        "image_id": image, "revision": runtime.REVISION, "docker_executable": "/docker"})
    calls = []
    def invoke(args, **kwargs):
        calls.append(args)
        if args[1] == "run":
            return SimpleNamespace(returncode=0, stdout=CONTAINER + "\n", stderr="")
        if args[1] == "exec" and "exit 1" in args[-1]:
            return SimpleNamespace(returncode=1, stdout="", stderr=stderr)
        if args[1] == "inspect":
            return SimpleNamespace(returncode=0, stdout=container_metadata(owner="not-used-for-exec"), stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(runtime.subprocess, "run", invoke)
    env = runtime.TaskRuntime({"setup": {}}, IMAGE)
    try:
        assert env.call("bash", {"command": "printf fixture >&2; exit 1"}) == stderr
        assert env._commands.uncertainty is None
        assert len(env.snapshot()["events"]) == 1
        assert sum(c[1] == "exec" and "exit 1" in c[-1] for c in calls) == 1
    finally:
        env.close()
