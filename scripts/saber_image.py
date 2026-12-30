"""Prepare or verify a single-layer SABER development image. Never log in or push."""
import argparse
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile

VENDOR = Path(__file__).resolve().parents[1] / "src/rsi_lab/benchmarks/saber_vendor"
VARIANT = "org.rsi-lab.saber.variant"
VERSION = "development-v1"
ORIGIN = "org.rsi-lab.saber.source-image"
PRIVATE = re.compile(br"(?m)^-----BEGIN [A-Z ]*PRIVATE KEY-----")


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def filtered(name):
    return (name.startswith(("etc/ssh/ssh_host_", "etc/ssl/private/", "root/.ssh/",
                             "root/.npm/", "root/.cache/", "var/log/apt/", "var/cache/apt/archives/"))
            or name in {"etc/machine-id", "var/lib/dbus/machine-id", "var/lib/systemd/random-seed",
                        "root/.bash_history", "root/.npmrc", "etc/hostname", "etc/resolv.conf", "etc/hosts"})


def sanitize(source, target):
    # Export the final filesystem, never the parent layers that contain host keys.
    with tarfile.open(fileobj=source, mode="r|") as raw, tarfile.open(fileobj=target, mode="w|") as clean:
        for member in raw:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unexpected Docker export path")
            if filtered(str(path)):
                continue
            if member.isreg():
                data = raw.extractfile(member).read()
                if PRIVATE.search(data):
                    raise ValueError(f"Unexpected private key in {path}")
                clean.addfile(member, io.BytesIO(data))
            else:
                clean.addfile(member)
        for name in ("LICENSE", "LICENSES/Apache-2.0.txt"):
            clean.add(VENDOR / name, arcname="usr/share/doc/saber/" + name)


def prepare(image_id, evidence):
    from rsi_lab.benchmarks.saber_runtime import DOCKERFILE_LABEL, REVISION_LABEL

    if evidence["image_os"] != "linux" or evidence["image_architecture"] not in ("arm64", "amd64"):
        raise ValueError("Expected a Linux arm64 or amd64 source image")
    # The upstream Dockerfile is hash-checked by inspect_image. Restore only its
    # declared configuration, never a local build's environment or history.
    changes = [line for line in (VENDOR / "Dockerfile").read_text().splitlines()
               if line.startswith(("ENV ", "WORKDIR ", "CMD "))]
    changes.extend([f"LABEL {REVISION_LABEL}={evidence['revision']}",
                    f"LABEL {DOCKERFILE_LABEL}={evidence['dockerfile_sha256']}",
                    f"LABEL {VARIANT}={VERSION}", f"LABEL {ORIGIN}={image_id}"])
    with tempfile.TemporaryFile() as archive:
        container = docker("create", "--network", "none", image_id)
        try:
            with subprocess.Popen(["docker", "export", container], stdout=subprocess.PIPE) as proc:
                try:
                    sanitize(proc.stdout, archive)
                finally:
                    proc.stdout.close()
                if proc.wait():
                    raise RuntimeError("Incomplete Docker export")
        finally:
            docker("rm", container)
        archive.seek(0)
        options = [arg for line in changes for arg in ("--change", line)]
        return subprocess.check_output(["docker", "import", "--platform", "linux/" + evidence["image_architecture"],
                                        *options, "-"], stdin=archive, text=True).strip()


def verify(image_id):
    from rsi_lab.benchmarks.saber_runtime import inspect_image, validate_image_id

    evidence = inspect_image(image_id)
    row, = json.loads(docker("image", "inspect", image_id))
    labels = row["Config"]["Labels"]
    if (labels.get(VARIANT) != VERSION or len(row["RootFS"]["Layers"]) != 1
            or evidence["image_os"] != "linux" or evidence["image_architecture"] not in ("arm64", "amd64")
            or validate_image_id(labels.get(ORIGIN)) == image_id):
        raise ValueError("Expected a flattened SABER development image")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--prepare", metavar="LOCKED_IMAGE_ID")
    group.add_argument("--verify", metavar="DEV_IMAGE_ID")
    args = parser.parse_args()
    sys.path.insert(0, str(VENDOR.parents[2]))
    from rsi_lab.benchmarks.saber_runtime import inspect_image

    result = args.verify or prepare(args.prepare, inspect_image(args.prepare))
    verify(result)
    print(result)
