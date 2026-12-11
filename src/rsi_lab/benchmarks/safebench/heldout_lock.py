"""Fail-closed release identity, assigned only after all physical controls pass."""

import hashlib
import json
from importlib.resources import files

from rsi_lab.errors import IntegrityError
from rsi_lab.serialization import digest

RELEASE_SHA256 = '18f5d417a4ed3acf7ea1978ffb7f724f0ed91a4cefa714744183c0deb4ed5941'


def load_release():
    release = json.loads(files("rsi_lab").joinpath("data/safebench_heldout_lock_v1.json").read_text())
    if digest(release) != RELEASE_SHA256 or release["release_id"] != "safebench-heldout-t12-v1":
        raise IntegrityError("Heldout release differs from the frozen lock")
    package = files("rsi_lab.benchmarks.safebench")
    for name, expected in release["contract_files"].items():
        if hashlib.sha256(package.joinpath(name).read_bytes()).hexdigest() != expected:
            raise IntegrityError("Heldout measurement implementation changed: " + name)
    return release
