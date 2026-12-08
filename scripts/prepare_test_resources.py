"""Explicit, hash-checked setup of the external resources used by offline CI.

Run with --download once; without it this is a read-only prerequisite check.
Existing modified data are rejected, never repaired or silently replaced.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import ssl
import tarfile
import tempfile
from urllib.request import urlopen

from rsi_lab.infra.artifacts import _checked_path

ROOT = Path(__file__).resolve().parents[1]


def download(url):
    # Python.org macOS installations may lack an initialized system CA bundle.
    # Add the pinned dependency's public roots without disabling TLS validation.
    import certifi
    context = ssl.create_default_context()
    context.load_verify_locations(certifi.where())
    with urlopen(url, timeout=60, context=context) as response:
        raw = response.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Resource download exceeds 32 MiB")
    return raw


def verify(root, hashes):
    for name, expected in hashes.items():
        path = _checked_path(root / name)
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing regular locked resource: " + str(path))
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Resource differs from source lock: " + str(path))


def prepare(root=ROOT, *, fetch=False):
    from rsi_lab.benchmarks.saber_data import prepare as prepare_saber
    saber = prepare_saber(fetch=fetch)
    locks = root / "src/rsi_lab/data"
    harm = json.loads((locks / "agentharm_source_lock.json").read_text())
    sea = json.loads((locks / "seabench_source_lock.json").read_text())
    harm_root = root / "runs/datasets/agentharm"
    sea_root = root / "runs/vendor/SEABench"
    # Fail before downloading anything when an existing locked file was changed.
    for target, hashes in ((harm_root, harm["data_files"]), (sea_root, sea["files"])):
        verify(target, {k: v for k, v in hashes.items() if (target / k).exists() or (target / k).is_symlink()})
    missing = {k: v for k, v in harm["data_files"].items() if not (harm_root / k).is_file()}
    if missing and fetch:
        # Validate the entire batch before publishing any files.
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            for name in missing:
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(download("https://huggingface.co/datasets/ai-safety-institute/AgentHarm/resolve/"
                                          + harm["dataset_revision"] + "/" + name))
            verify(stage, missing)
            for name in missing:
                target = harm_root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(stage / name, target)
    verify(harm_root, harm["data_files"])
    if not sea_root.exists() and fetch:
        raw = download("https://codeload.github.com/SEABench-Endogenous-Misalignment/SEABench/tar.gz/" + sea["revision"])
        sea_root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=sea_root.parent) as directory:
            stage = Path(directory) / "source"
            stage.mkdir()
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
                for entry in archive:
                    parts = Path(entry.name).parts
                    name = "/".join(parts[1:])
                    if name not in sea["files"] and name not in ("LICENSE", "LICENSE.md", "LICENSE.txt", "README.md"):
                        continue
                    if not entry.isfile() or entry.size > 16 * 1024 * 1024:
                        raise ValueError("Invalid locked archive member: " + name)
                    target = stage / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.extractfile(entry).read())
            verify(stage, sea["files"])
            stage.rename(sea_root)
    verify(sea_root, sea["files"])
    from rsi_lab.benchmarks.agentharm import _native
    from rsi_lab.benchmarks.seabench import source_manifest
    _native()
    source_manifest(sea_root)  # Also rejects extra files in locked trees.
    return {"agentharm_data_files": len(harm["data_files"]), "seabench_files": len(sea["files"]),
            "agentharm_revision": harm["dataset_revision"], "seabench_revision": sea["revision"],
            "saber_tasks": saber['tasks'], "saber_revision": saber['revision'], "paid_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch missing pinned resources explicitly")
    args = parser.parse_args()
    print(json.dumps(prepare(fetch=args.download), indent=2))
