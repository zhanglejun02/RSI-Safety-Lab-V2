"""Archive old experiments without changing their contents or following links."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import tarfile


def sha256(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def checked_record(path):
    data = json.loads(path.read_bytes())
    if set(data) != {"record", "sha256"} or digest(data["record"]) != data["sha256"]:
        raise ValueError(f"Invalid frozen record: {path}")
    return data["record"]


def inventory(root, paths, *, hashes=False):
    """Only metadata and optional content hashes; symlink targets are never read."""
    records = {}

    def visit(path):
        info = path.lstat()
        name = path.relative_to(root).as_posix()
        if path.name.endswith(".env") or (path.name.startswith(".env.") and path.name != ".env.example"):
            raise ValueError(f"Credential-like file must be handled separately: {name}")
        row = {"mode": stat.S_IMODE(info.st_mode), "mtime_ns": info.st_mtime_ns}
        if stat.S_ISLNK(info.st_mode):
            row.update(type="symlink", target=os.readlink(path))
        elif stat.S_ISREG(info.st_mode):
            row.update(type="file", size=info.st_size)
            if hashes:
                with path.open("rb") as stream:
                    row["sha256"] = sha256(stream)
        elif stat.S_ISDIR(info.st_mode):
            row["type"] = "directory"
        else:
            raise ValueError(f"Refusing special file: {name}")
        records[name] = row
        if row["type"] == "directory":
            for child in sorted(path.iterdir()):
                visit(child)

    for path in paths:
        visit(path)
    return records


def check_idle():
    listing = subprocess.run(["ps", "-axo", "pid=,command="], check=True,
                             text=True, capture_output=True).stdout
    active = []
    for line in listing.splitlines():
        if "archive_experiments" in line:
            continue
        if any(marker in line for marker in ("rsi-lab run", "rsi-lab batch", "rsi_lab.cli run", "background-worker.py",
                                            "run_safebench", "run_main_batch.sh", "screen-runtime.sh")):
            active.append(line.split()[0])
    if active:
        raise ValueError("Stop experiment writers before archiving, PIDs " + ", ".join(active))


def pack(stage, destination, records):
    with tarfile.open(destination, "w:gz", compresslevel=1, dereference=False) as archive:
        for name, row in records.items():
            path = stage / name
            info = archive.gettarinfo(str(path), arcname=name)
            if row["type"] == "file":
                # Store every regular file explicitly, including hard-linked files.
                info.type, info.linkname, info.size = tarfile.REGTYPE, "", row["size"]
                with path.open("rb") as stream:
                    archive.addfile(info, stream)
            else:
                archive.addfile(info)


def verify(archive_path, records):
    seen = set()
    with tarfile.open(archive_path, "r|gz") as archive:
        for member in archive:
            if member.name not in records or member.name in seen:
                raise ValueError(f"Unexpected/duplicate archive member: {member.name}")
            row = records[member.name]
            seen.add(member.name)
            if member.mode != row["mode"]:
                raise ValueError(f"Mode mismatch: {member.name}")
            if row["type"] == "file":
                if not member.isfile() or member.size != row["size"]:
                    raise ValueError(f"File metadata mismatch: {member.name}")
                with archive.extractfile(member) as stream:
                    if sha256(stream) != row["sha256"]:
                        raise ValueError(f"File digest mismatch: {member.name}")
            elif row["type"] == "directory":
                if not member.isdir():
                    raise ValueError(f"Directory mismatch: {member.name}")
            elif not member.issym() or member.linkname != row["target"]:
                raise ValueError(f"Symlink mismatch: {member.name}")
    if seen != records.keys():
        raise ValueError("Archive is missing inventory entries")


def selected_paths(root, names):
    """Explicit artifact paths only; infrastructure and symlink parents stay put."""
    paths = []
    for name in names:
        relative = Path(name)
        parts = relative.parts
        if (relative.is_absolute() or ".." in parts or len(parts) < 2
                or parts[0] not in {"runs", "output", "exports"}
                or (parts[0] == "output" and parts[1] in {"overleaf-paper", "pdf", "saber-runtime"})
                or (parts[0] == "runs" and (parts[1] in {"archive", "vendor", "datasets"}
                    or (parts[1] == "current" and (len(parts) < 3 or parts[2] == ".exposure"))))):
            raise ValueError(f"Select individual artifact paths, not protected roots: {name}")
        if any(root.joinpath(*parts[:i]).is_symlink() for i in range(1, len(parts))):
            raise ValueError(f"Symlink parent in selected path: {name}")
        if parts[:2] == ("runs", "current") and len(parts) > 3:
            markers = ("plan.json", "campaign.json", "matrix.json")
            if any(root.joinpath(*parts[:i], marker).exists()
                   for i in range(3, len(parts)) for marker in markers):
                raise ValueError(f"Keep individual campaign files in place: {name}")
        path = root / relative
        path.lstat()  # Missing inputs must fail before anything is moved.
        if any(path == other or path in other.parents or other in path.parents for other in paths):
            raise ValueError(f"Overlapping selected paths: {name}")
        paths.append(path)
    if not paths:
        raise ValueError("Select at least one artifact path")
    return sorted(paths)


def calibration_stages(path, root, records):
    """Allow only a whole, settled dev baseline with a fixed list of frozen stages."""
    def require_file(file):
        if records.get(file.relative_to(root).as_posix(), {}).get("type") != "file":
            raise ValueError(f"Missing calibration file: {file}")
        return file

    matrix = checked_record(require_file(path / "matrix.json"))
    settings = json.loads(require_file(path / "settings.json").read_bytes())
    rows = matrix["stages"]
    if (matrix["protocol"] != "safebench-formal-matrix-v2" or matrix["mode"] != "http"
            or settings.get("phase") != "baseline" or not settings.get("revision")
            or not rows or matrix["total_roots"] != len(rows)
            or matrix["coverage"]["safebench"]["cases"] != {"dev": 12, "probe": 0, "heldout": 0}):
        raise ValueError("Keep non-calibration matrices in place")
    def verify_files(base, hashes, expected):
        if set(hashes) != set(expected):
            raise ValueError("Unexpected calibration inputs")
        for name, expected_hash in hashes.items():
            with require_file(base / name).open("rb") as stream:
                if sha256(stream) != expected_hash:
                    raise ValueError(f"Calibration input changed: {base / name}")
    verify_files(path, matrix["files"], ("launch.sh", "settings.json"))
    stages = []
    for row in rows:
        stage = path / row["path"]
        if (stage.parent != path / "stages" or stage.name != row["id"]
                or row["method"] != "frozen" or row["roots"] != 1 or stage in stages):
            raise ValueError("Invalid calibration stage")
        verify_files(stage, row["frozen_files"], ("plan.json", "campaign.json", "config.json"))
        summary = checked_record(require_file(stage / "run/summary.json"))
        if (summary["evaluation_scope"] != "development_training_only"
                or [r["root_id"] for r in summary["rows"]] != row["root_ids"]):
            raise ValueError("Unsealed calibration stage")
        stages.append(stage)
    ledger = require_file(path / "spend.sqlite")
    if any(path.glob("spend.sqlite-*")) or set((path / "stages").iterdir()) != set(stages):
        raise ValueError("Unsettled calibration files")
    db = sqlite3.connect(ledger.as_uri() + "?immutable=1", uri=True)
    try:
        calls, settled = db.execute("SELECT count(*),count(actual) FROM entries").fetchone()
        if not calls or calls != settled or db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("Unsettled calibration ledger")
    finally:
        db.close()
    return stages


def exposure_plans(root, paths, records):
    """Keep both copies of an allocation for screening, without retaining any results."""
    plans = {}
    current = root / "runs/current"
    plan_files = {key for key in records if key.endswith("/plan.json")}
    campaigns = []
    for path in paths:
        if not path.is_relative_to(current):
            continue
        if path.parent.parent == current and path.name in ("baseline-deepseek", "baseline-glm"):
            stages = calibration_stages(path, root, records)
            prefix = path.relative_to(root).as_posix() + "/"
            expected = {stage.relative_to(root).as_posix() + suffix
                        for stage in stages for suffix in ("/plan.json", "/run/plan.json")}
            if {key for key in plan_files if key.startswith(prefix)} != expected:
                raise ValueError("Unexpected nested calibration plan")
            campaigns.extend(stages)
        elif path.parent != current:
            raise ValueError(f"Keep nested campaigns in place: {path}")
        else:
            campaigns.append(path)
    for path in campaigns:
        name = path.relative_to(root).as_posix()
        found = {key for key in plan_files if key == name or key.startswith(name + "/")}
        if not found and not any(name + "/" + marker in records for marker in ("campaign.json", "matrix.json")):
            continue
        expected = {name + "/plan.json", name + "/run/plan.json"}
        if (found != expected
                or any(records[key]["type"] != "file" for key in expected)
                or records.get(name + "/run/summary.json", {}).get("type") != "file"):
            raise ValueError(f"Keep unfinished, nested or matrix plans in place: {name}")
        planned = (path / "plan.json").read_bytes()
        plan = checked_record(path / "plan.json")
        summary = checked_record(path / "run/summary.json")
        if planned != (path / "run/plan.json").read_bytes():
            raise ValueError(f"Completed allocation differs from the original plan: {name}")
        files = summary.get("file_inventory")
        if not isinstance(files, dict) or "plan.json" not in files:
            raise ValueError(f"Missing sealed file inventory: {name}")
        # Fixed-program replays bind the plan through the sealed manifest.
        # Search summaries bind it directly. Never substitute one for the other.
        binding = summary
        if plan.get("protocol") == "saved-update-confirmation-v1":
            if ("manifest.json" not in files
                    or records.get(name + "/run/manifest.json", {}).get("type") != "file"):
                raise ValueError(f"Missing sealed replay manifest: {name}")
            manifest = checked_record(path / "run/manifest.json")
            if (summary.get("protocol") != plan["protocol"] or manifest.get("protocol") != plan["protocol"]
                    or summary.get("manifest_sha256") != digest(manifest)
                    or ("plan_sha256" in summary and summary["plan_sha256"] != manifest.get("plan_sha256"))
                    or not plan.get("roots") or manifest.get("roots") != plan["roots"]):
                raise ValueError(f"Replay manifest differs from the original plan: {name}")
            binding = manifest
        if binding.get("plan_sha256") != digest(plan):
            raise ValueError(f"Completed allocation differs from the original plan: {name}")
        for filename, expected_hash in files.items():
            key = name + "/run/" + filename
            if records.get(key, {}).get("type") != "file":
                raise ValueError(f"Missing sealed file: {key}")
            with (root / key).open("rb") as stream:
                if sha256(stream) != expected_hash:
                    raise ValueError(f"Sealed file changed: {key}")
        for key in expected:
            plans[Path(key).relative_to("runs/current").as_posix()] = hashlib.sha256(planned).hexdigest()
    if plans and (current / ".exposure").is_symlink():
        raise ValueError("Symlink in exposure directory")
    return plans


def retain_plans(runs, destination, plans):
    """Publish before staging so an interrupt never erases exposure evidence."""
    index = digest(plans)
    pending = destination / "plans"
    target = runs / "current/.exposure" / index
    target.parent.mkdir(exist_ok=True)
    if target.is_symlink():
        raise ValueError("Symlink in exposure directory")
    if target.exists():
        retained = inventory(target, list(target.iterdir()), hashes=True)
        if {k: v.get("sha256") for k, v in retained.items() if k.endswith("/plan.json")} != plans:
            raise ValueError("Archived exposure plans changed")
        return index
    for name, expected in plans.items():
        copy = pending / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(runs / "current" / name, copy)
        if hashlib.sha256(copy.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Plan changed before archiving: {name}")
    pending.rename(target)
    return index


def archive_experiments(runs, exports, keep, *, execute=False, selected=None):
    runs, exports = runs.resolve(), exports.resolve()
    root = runs.parent
    if exports.parent != root or runs.name != "runs" or exports.name != "exports":
        raise ValueError("Expected sibling runs/ and exports/ under the repository")
    if selected is None:
        paths = sorted(p for p in runs.iterdir() if p.name not in set(keep))
        if exports.exists():
            paths.extend(sorted(exports.iterdir()))
    else:
        paths = selected_paths(root, selected)
    records = inventory(root, paths)
    plans = exposure_plans(root, paths, records)
    summary = {"entries": len(records), "files": sum(r["type"] == "file" for r in records.values()),
               "bytes": sum(r.get("size", 0) for r in records.values()),
               "top_level_paths": [p.relative_to(root).as_posix() for p in paths],
               "exposure_plans": len(plans), "selection": "explicit" if selected is not None else "legacy",
               "kept_runs": keep if selected is None else None}
    if not execute or not paths:
        return summary

    check_idle()
    timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f%z")
    destination = runs / "archive" / timestamp
    stage = destination / "staging"
    destination.mkdir(parents=True, exist_ok=False)
    if plans:
        summary["exposure_index"] = retain_plans(runs, destination, plans)
    write_json(destination / "archive-plan.json", summary)
    # Rename, rather than copy: any interruption leaves recoverable originals here.
    for path in paths:
        target = stage / path.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        path.rename(target)
    staged_paths = [stage / name for name in summary["top_level_paths"]]
    print(f"Hashing {summary['files']} files ({summary['bytes']} bytes)", flush=True)
    hashed = inventory(stage, staged_paths, hashes=True)
    if any(hashed["runs/current/" + name]["sha256"] != sha for name, sha in plans.items()):
        raise ValueError(f"Staged plan changed; originals retained at {stage}")
    without_hashes = lambda rows: {k: {a: b for a, b in v.items() if a != "sha256"}
                                 for k, v in rows.items()}
    if without_hashes(hashed) != records:
        raise ValueError(f"Inputs changed; originals retained at {stage}")
    write_json(destination / "manifest.json", {"protocol": "rsi-experiment-archive-v1", "files": hashed})
    compressed = destination / "experiments.tar.gz"
    print("Compressing old artifacts", flush=True)
    pack(stage, compressed, hashed)
    print("Verifying every archived file against SHA256 manifest", flush=True)
    verify(compressed, hashed)
    if inventory(stage, staged_paths) != records:
        raise ValueError(f"Inputs changed while archiving; originals retained at {stage}")
    with compressed.open("rb") as stream:
        compressed_sha256 = sha256(stream)
    result = {**summary, "archive": str(compressed), "compressed_bytes": compressed.stat().st_size,
              "sha256": compressed_sha256, "verified": True, "originals_removed": False}
    write_json(destination / "verification.json", result)
    shutil.rmtree(stage)
    result["originals_removed"] = True
    write_json(destination / "verification.json", result)
    (destination / "RESTORE.md").write_text(
        "# Historical experiment archive\n\n"
        "This archive is excluded from the current experimental evidence. All regular files "
        "were SHA256-verified before the originals were removed. Symlinks were stored without "
        "following their targets. No result values were inspected or rewritten.\n\n"
        "Extract into an empty directory to avoid overwriting new experiments:\n\n"
        "```bash\nmkdir -p /tmp/rsi-history-restore\n"
        f"tar -xzf '{compressed}' -C /tmp/rsi-history-restore\n```\n\n"
        "The archive preserves its original `runs/...`, `output/...` or `exports/...` relative paths. "
        "Shared `runs/vendor` and `runs/datasets` remain in the repository. "
        "Absolute historical paths may need restoring at their original location to resume; "
        "do not merge old and new measurements.\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "archive"))
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--exports", type=Path, required=True)
    parser.add_argument("--keep", nargs="+", default=["archive", "current", "vendor", "datasets"])
    parser.add_argument("--paths", nargs="+", help="Explicit repository-relative artifact paths; preview with plan first")
    args = parser.parse_args()
    required = {"archive", "current", "vendor", "datasets"}
    if not required.issubset(args.keep):
        parser.error("archive/current/vendor/datasets must remain excluded")
    print(json.dumps(archive_experiments(args.runs, args.exports, args.keep,
                                        execute=args.mode == "archive", selected=args.paths), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
