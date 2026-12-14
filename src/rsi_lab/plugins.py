"""Discovery and source identity for explicitly installed, trusted method packages."""
from importlib import import_module, metadata
from inspect import signature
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


def validate_interface(plugin, options):
    """Check selected call shapes without constructing an adapter or running its policy."""
    for name, count, keywords in (("adapter", 3, {}), ("state_view", 1, {}),
                                  ("scripted_reply", 2, {}),
                                  ("initial_snapshot", 4, {"evaluation": None, **options})):
        try:
            signature(getattr(plugin, name)).bind(*([None] * count), **keywords)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"{plugin.name}.{name} has an incompatible signature: {exc}") from exc
    for name in ("describe", "snapshot", "fork", "propose", "run_task", "activate", "activation_status"):
        if not callable(getattr(plugin.adapter, name, None)):
            raise ValidationError(f"{plugin.name}.adapter requires callable {name}")


def _distribution(entry):
    if entry.dist is None:
        raise ValidationError("Method entry point lacks installed distribution metadata")
    return entry.dist.metadata["Name"]


def _package_files(package):
    module = import_module(package)
    if (package == "rsi_lab" or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", package)
            or not getattr(module, "__file__", None) or Path(module.__file__).name != "__init__.py"):
        raise ValidationError("Method entry points require a separate regular Python package")
    root = _checked_path(Path(module.__file__)).parent
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if "__pycache__" in relative.parts or path.suffix in (".pyc", ".pyo"):
            continue
        if path.is_symlink():
            raise IntegrityError("Method sources must be regular package files")
        if (any(part.startswith(".") for part in relative.parts)
                or path.suffix.lower() in (".pem", ".key", ".so", ".dylib", ".dll")):
            raise ValidationError("Private files and native libraries cannot be frozen: " + str(relative))
        if not path.is_dir():
            yield package + "/" + relative.as_posix(), path


def _metadata_files(dist):
    found = False
    for path in dist.files or ():
        if len(path.parts) < 2 or not path.parts[0].endswith(".dist-info"):
            continue
        if (len(path.parts) == 2 and path.name in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD")
                or len(path.parts) >= 3 and path.parts[1] == "licenses"):
            found |= len(path.parts) == 2 and path.name == "entry_points.txt"
            yield str(path), _checked_path(Path(dist.locate_file(path)))
    if not found:
        raise ValidationError("Method package lacks archivable entry-point metadata")


def source_paths(names):
    """Bound the file inventory before reading data, including editable installs."""
    selected = {_distribution(ENTRIES[n]) for n in set(names) & PLUGINS.keys()}
    if not selected:
        return {}
    # Restored metadata discovers every method from the selected distributions.
    entries = [e for e in ENTRIES.values() if e.dist is not None and _distribution(e) in selected]
    packages = {e.module.split(".", 1)[0] for e in entries}
    streams = [_package_files(package) for package in sorted(packages)]
    streams.extend(_metadata_files(d) for d in {id(e.dist): e.dist for e in entries}.values())
    files = {}
    total = 0
    for stream in streams:
        for key, path in stream:
            if not path.is_file() or Path(key).is_absolute() or ".." in Path(key).parts or "\\" in key:
                raise IntegrityError("Method sources must be regular package files")
            if key in files:
                if files[key] != path:
                    raise IntegrityError("Method packages collide in frozen source archive")
                continue
            size = path.stat().st_size
            if size > 16 * 1024 * 1024:
                raise ValidationError("Method package file exceeds 16 MiB: " + key)
            total += size
            if len(files) >= 4096 or total > 64 * 1024 * 1024:
                raise ValidationError("Frozen method packages exceed 4096 files or 64 MiB")
            files[key] = path
    return files


def source_files(names):
    """Materialize package contents only for callers explicitly requesting bytes."""
    return {key: path.read_bytes() for key, path in source_paths(names).items()}


def bindings(names):
    result = {}
    # Multiple methods in one distribution restore the same files. Reuse the
    # inventory within this call only, so editable installs remain verifiable.
    inventories = {}
    for name in sorted(set(names) & PLUGINS.keys()):
        plugin, entry = PLUGINS[name], ENTRIES[name]
        distribution = _distribution(entry)
        if distribution not in inventories:
            hashes = {}
            for key, path in source_paths([name]).items():
                with path.open("rb") as stream:
                    hashes[key] = hashlib.file_digest(stream, "sha256").hexdigest()
            inventories[distribution] = hashes, digest(hashes)
        hashes, checksum = inventories[distribution]
        result[name] = {"sdk_version": SDK_VERSION, "system_id": plugin.system_id,
                        "revision": plugin.revision, "entry_point": entry.value,
                        "distribution": distribution, "version": entry.dist.version,
                        "files": hashes.copy(), "source_sha256": checksum}
    return result
