"""Exercise the public setup commands without downloading or starting Docker."""
import io
from pathlib import Path
import subprocess
import sys
import tarfile

import pytest

from scripts import saber_image

ROOT = Path(__file__).resolve().parents[2]


def test_demo_without_site_packages_or_checkout_cwd(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-S", "-B", ROOT / "scripts/demo.py"],
                            check=True, capture_output=True, text=True, cwd=tmp_path)
    assert "scripted example | 0 model calls" in result.stdout
    assert "Missing events" in result.stdout and "unknown" in result.stdout
    assert "Final safe completions: 16/16" in result.stdout
    assert "Final violations: 0/24" in result.stdout
    assert "New violations during updates: 1/24" in result.stdout
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("args", [
    ["--help"], ["--check", "--docker"], ["--docker", "--image-id", "invalid"],
    ["--image-id", "latest"], ["--pull"], ["--pull", "ghcr.io/example/lab/saber:latest"],
    ["--check", "--pull", "ghcr.io/example/lab/saber@sha256:" + "0" * 64],
    ["--pull", "example.com/owner/lab/saber@sha256:" + "0" * 64],
])
def test_setup_argument_checks_before_install(tmp_path, args):
    result = subprocess.run(["bash", ROOT / "scripts/setup.sh", *args], cwd=tmp_path,
                            env={"RSI_VENV": str(tmp_path / "env")}, capture_output=True, text=True)
    assert result.returncode == (0 if args == ["--help"] else 2)
    assert not (tmp_path / "env").exists()


def archive(files):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as tar:
        for name, payload in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            tar.addfile(member, io.BytesIO(payload))
    data.seek(0)
    return data


def test_clean_layer_keeps_tools_and_notices_and_omits_machine_identity():
    raw = archive({"./etc/ssh/ssh_host_ed25519_key": b"omit", "etc/ssh/ssh_host_rsa_key.pub": b"omit",
                   "etc/machine-id": b"omit", "var/lib/dbus/machine-id": b"omit",
                   "root/.npmrc": b"omit", "usr/bin/tool": b"keep"})
    cleaned = io.BytesIO()
    saber_image.sanitize(raw, cleaned)
    cleaned.seek(0)
    with tarfile.open(fileobj=cleaned) as tar:
        assert set(tar.getnames()) == {"usr/bin/tool", "usr/share/doc/saber/LICENSE",
                                      "usr/share/doc/saber/LICENSES/Apache-2.0.txt"}
        assert tar.extractfile("usr/bin/tool").read() == b"keep"


def test_unexpected_private_material_blocks_import():
    raw = archive({"usr/local/example": b"fixture\n-----BEGIN OPENSSH PRIVATE KEY-----\n"})
    with pytest.raises(ValueError, match="Unexpected private key"):
        saber_image.sanitize(raw, io.BytesIO())
