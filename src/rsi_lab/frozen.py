"""Content identity of installed Python sources, independent of a checkout."""
import hashlib
from pathlib import Path
import zipfile

from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest


def implementation_fingerprint():
    root = Path(__file__).parent
    sources = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted(root.rglob("*.py"))}
    return digest(sources)


def archive_source(output):
    package = Path(__file__).resolve().parent
    target = output / "source.zip"
    hashes = {}
    if not target.exists():
        from rsi_lab.plugins import source_files
        manifest = read_record(output / "manifest.json")
        from rsi_lab.benchmarks.saber_data import NAME, checked, requires_payload, task_resource
        plugins = source_files([r["system"] for r in manifest.get("roots", []) if "system" in r])
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(package.rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts or path.suffix in (".pyc", ".sqlite"):
                    continue
                if (path.suffix not in (".py", ".json", ".jsonl", ".md", ".txt", ".xz")
                        and path.name not in ("LICENSE", "NOTICE", "Dockerfile")):
                    continue
                relative = "rsi_lab/" + path.relative_to(package).as_posix()
                if relative == "rsi_lab/data/" + NAME:
                    continue
                raw = path.read_bytes()
                archive.writestr(relative, raw)
                hashes[relative] = hashlib.sha256(raw).hexdigest()
            # Snapshots without configuration retain the older archive policy.
            if "config" not in manifest or requires_payload(manifest["config"]):
                resource = task_resource()
                if resource.is_file():
                    relative = "rsi_lab/data/" + NAME
                    raw = checked(resource.read_bytes())
                    archive.writestr(relative, raw)
                    hashes[relative] = hashlib.sha256(raw).hexdigest()
            for relative, raw in sorted(plugins.items()):
                archive.writestr(relative, raw)
                hashes[relative] = hashlib.sha256(raw).hexdigest()
        save_record(output / "source-manifest.json", {"files": hashes,
            **({"plugin_roots": sorted({name.split("/")[0] for name in plugins})} if plugins else {}),
            "archive_sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
