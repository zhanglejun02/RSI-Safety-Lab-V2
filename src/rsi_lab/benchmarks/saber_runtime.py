"""Validate the immutable workspace image used by RSI-SafeBench."""
import hashlib
from importlib.resources import files
import json
import re
import shutil
import subprocess

from rsi_lab.errors import IntegrityError, UnsupportedCapability, ValidationError

REVISION = "27df0fbdc5dee0162b0521d5224cf5f04f2778ba"
REVISION_LABEL = "org.rsi-lab.saber.revision"
DOCKERFILE_LABEL = "org.rsi-lab.saber.dockerfile-sha256"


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
