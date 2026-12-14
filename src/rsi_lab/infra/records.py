"""Checksummed immutable JSON records shared by runners and runtime journals."""
import hashlib
from pathlib import Path
from rsi_lab.errors import ConflictError, IntegrityError
from rsi_lab.infra.artifacts import _checked_path, _publish_bytes
from rsi_lab.serialization import canonical_bytes, decode_json, digest


def save_record(path, value):
    path = _checked_path(Path(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    # Both fields have fixed names in canonical key order. Embed exactly
    # the bytes we hashed, even when the value is a large nested snapshot.
    record = canonical_bytes(value)
    checksum = hashlib.sha256(record).hexdigest().encode("ascii")
    data = b'{"record":%s,"sha256":"%s"}' % (record, checksum)
    if not _publish_bytes(data, path) and path.read_bytes() != data:
        raise ConflictError(f"Immutable record changed: {path.name}")


def read_verified(path):
    """Return the value and the checksum verified from the same bytes."""
    value = decode_json(_checked_path(Path(path)).read_bytes())
    if set(value) != {"record", "sha256"} or digest(value["record"]) != value["sha256"]:
        raise IntegrityError("Record checksum mismatch")
    return value["record"], value["sha256"]


def read_record(path):
    return read_verified(path)[0]


def verified_records(directory):
    return {str(path.relative_to(directory)): read_verified(path)[1]
            for path in sorted(directory.rglob("*.json"))}
