"""Offline source/image/namespace contracts; these tests are not Docker evidence."""
import hashlib
from importlib.resources import files
import json
from types import SimpleNamespace

import pytest

from rsi_lab.benchmarks import saber_runtime as runtime
from rsi_lab.errors import IntegrityError, OutcomeUnknown, UnsupportedCapability, ValidationError

IMAGE = "sha256:" + "a" * 64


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
