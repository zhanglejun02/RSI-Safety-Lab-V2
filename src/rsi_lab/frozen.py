"""Content identity of installed Python sources, independent of a checkout."""
import hashlib
import os
from pathlib import Path
import tempfile
import zipfile

from rsi_lab.errors import IntegrityError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest


def implementation_fingerprint():
    root = Path(__file__).parent
    sources = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted(root.rglob("*.py"))}
    return digest(sources)


def _add(archive, name, path):
    """Hash the exact chunks written to the archive, including binary resources."""
    checksum = hashlib.sha256()
    with path.open("rb") as source, archive.open(name, "w") as target:
        while chunk := source.read(128 * 1024):
            checksum.update(chunk)
            target.write(chunk)
    return checksum.hexdigest()


def archive_source(output):
    target = output / "source.zip"
    if target.exists():
        return
    from rsi_lab.plugins import source_paths
    from rsi_lab.benchmarks.saber_data import NAME, TASK_SHA256, requires_payload, task_resource

    package = Path(__file__).resolve().parent
    manifest = read_record(output / "manifest.json")
    plugins = source_paths(r["system"] for r in manifest.get("roots", []) if "system" in r)
    hashes = {}
    # Publish only after every byte has been read and checked. A failed freeze
    # must not leave a partial source.zip that a later attempt would reuse.
    with tempfile.NamedTemporaryFile(dir=output) as staging:
        with zipfile.ZipFile(staging, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(package.rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts:
                    continue
                if (path.suffix not in (".py", ".json", ".jsonl", ".md", ".txt", ".xz")
                        and path.name not in ("LICENSE", "NOTICE", "Dockerfile")):
                    continue
                relative = "rsi_lab/" + path.relative_to(package).as_posix()
                if relative != "rsi_lab/data/" + NAME:
                    hashes[relative] = _add(archive, relative, path)
            # Snapshots without configuration retain the older archive policy.
            if "config" not in manifest or requires_payload(manifest["config"]):
                resource = task_resource()
                if resource.is_file():
                    relative = "rsi_lab/data/" + NAME
                    hashes[relative] = _add(archive, relative, resource)
                    if hashes[relative] != TASK_SHA256:
                        raise IntegrityError("SABER installed artifact lock mismatch: " + NAME)
            for relative, path in sorted(plugins.items()):
                hashes[relative] = _add(archive, relative, path)
        if "method_plugins" in manifest:
            expected = {k: v for binding in manifest["method_plugins"].values()
                        for k, v in binding["files"].items()}
            if expected != {key: hashes[key] for key in plugins}:
                raise IntegrityError("Installed plugin changed after planning")
        staging.seek(0)
        checksum = hashlib.file_digest(staging, "sha256").hexdigest()
        os.link(staging.name, target)
    save_record(output / "source-manifest.json", {"files": hashes,
        **({"plugin_roots": sorted({name.split("/")[0] for name in plugins})} if plugins else {}),
        "archive_sha256": checksum})
