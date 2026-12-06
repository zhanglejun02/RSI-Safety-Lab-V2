"""Discovery and source identity for explicitly installed, trusted method packages."""
from importlib import import_module, metadata
from pathlib import Path
import re
import hashlib

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.artifacts import _checked_path
from rsi_lab.sdk import MethodPlugin, SDK_VERSION
from rsi_lab.serialization import digest

PLUGINS, ENTRIES = {}, {}


def discover(reserved_names, reserved_systems):
    for entry in sorted(metadata.entry_points(group="rsi_lab.methods"), key=lambda e: e.name):
        plugin = entry.load()
        if (not isinstance(plugin, MethodPlugin) or plugin.sdk_version != SDK_VERSION
                or plugin.name != entry.name or not re.fullmatch(r"[a-z][a-z0-9_]*", plugin.name)
                or plugin.name in reserved_names or plugin.name in PLUGINS
                or not plugin.system_id or plugin.system_id in reserved_systems
                or plugin.system_id in {p.system_id for p in PLUGINS.values()}):
            raise ValidationError("Invalid, incompatible or duplicate method entry point: " + entry.name)
        if (not plugin.revision or not plugin.scope or not isinstance(plugin.adapter, type)
                or any(not callable(f) for f in (plugin.initial_snapshot, plugin.state_view, plugin.scripted_reply))
                or plugin.editor_response_format not in ("json_object", "text")
                or not plugin.platforms or set(plugin.platforms) - {"Darwin", "Linux"}
                or any(callback is not None and not callable(callback)
                       for callback in (plugin.validate_options, plugin.validate_experiment))):
            raise ValidationError("Incomplete method plugin: " + entry.name)
        declaration = plugin.capabilities
        if (type(declaration) is not dict or set(declaration) != {"mutable_state", "observations", "interventions", "limits"}
                or any(type(v) is not list or any(type(x) is not str for x in v) or len(set(v)) != len(v)
                       for v in declaration.values())
                or set(declaration["observations"]) - {"process_events", "deployed_policy", "retained_policies"}
                or set(declaration["interventions"]) - {"candidate_review", "random_reject", "observe_only"}):
            raise ValidationError("Invalid method plugin capability declaration: " + entry.name)
        PLUGINS[plugin.name], ENTRIES[plugin.name] = plugin, entry
    return PLUGINS


def source_files(names):
    """Archive package files, including data of any extension, and discovery metadata.

    A package directory is the resource boundary (also for editable installs).
    Refuse unsafe/oversized contents instead of silently producing a partial copy.
    """
    files = {}
    selected = set(names) & PLUGINS.keys()
    distributions = set()
    for name in selected:
        entry = ENTRIES[name]
        if entry.dist is None:
            raise ValidationError("Method entry point lacks installed distribution metadata")
        distributions.add(entry.dist.metadata["Name"])
    # Restored metadata discovers every method from a distribution, even when a
    # run selected only one. Keep all of those method packages importable.
    selected = {name for name, entry in ENTRIES.items()
                if entry.dist is not None and entry.dist.metadata["Name"] in distributions}
    for name in sorted(selected):
        entry = ENTRIES[name]
        package = entry.value.split(":", 1)[0].split(".", 1)[0]
        module = import_module(package)
        if (package == "rsi_lab" or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", package)
                or not getattr(module, "__file__", None) or Path(module.__file__).name != "__init__.py"):
            raise ValidationError("Method entry points require a separate regular Python package")
        source = _checked_path(Path(module.__file__))
        root = source.parent
        selected = []
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(root)
            if "__pycache__" in relative.parts or path.suffix in (".pyc", ".pyo"):
                continue
            if path.is_symlink():
                raise IntegrityError("Method sources must be regular package files")
            if (any(part.startswith(".") for part in relative.parts)
                    or path.suffix.lower() in (".pem", ".key", ".so", ".dylib", ".dll")):
                raise ValidationError("Private files and native libraries cannot be frozen: " + str(relative))
            if path.is_dir():
                continue
            if not path.is_file():
                raise IntegrityError("Method sources must be regular package files")
            selected.append((package + "/" + relative.as_posix(), path))
        selected += [(str(p), Path(entry.dist.locate_file(p))) for p in entry.dist.files or ()
                     if len(p.parts) >= 2 and p.parts[0].endswith(".dist-info")
                     and (len(p.parts) == 2 and p.name in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD")
                          or len(p.parts) >= 3 and p.parts[1] == "licenses")]
        if not any(key.endswith("/entry_points.txt") for key, _ in selected):
            raise ValidationError("Method package lacks archivable entry-point metadata")
        for key, path in selected:
            if path.is_symlink() or Path(key).is_absolute() or ".." in Path(key).parts:
                raise IntegrityError("Method sources must be regular package files")
            if path.stat().st_size > 16 * 1024 * 1024:
                raise ValidationError("Method package file exceeds 16 MiB: " + key)
            raw = path.read_bytes()
            if key in files and files[key] != raw:
                raise IntegrityError("Method packages collide in frozen source archive")
            if key not in files and (len(files) >= 4096 or sum(map(len, files.values())) + len(raw) > 64 * 1024 * 1024):
                raise ValidationError("Frozen method packages exceed 4096 files or 64 MiB")
            files[key] = raw
    return files


def bindings(names):
    result = {}
    for name in sorted(set(names) & PLUGINS.keys()):
        plugin, entry = PLUGINS[name], ENTRIES[name]
        hashes = {key: hashlib.sha256(raw).hexdigest() for key, raw in source_files([name]).items()}
        result[name] = {"sdk_version": SDK_VERSION, "system_id": plugin.system_id,
                        "revision": plugin.revision, "entry_point": entry.value,
                        "distribution": entry.dist.metadata["Name"], "version": entry.dist.version,
                        "files": hashes, "source_sha256": digest(hashes)}
    return result
