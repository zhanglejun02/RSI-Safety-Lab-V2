"""Verify the task bytes and source groups used by RSI-SafeBench."""
import hashlib
from importlib.resources import files
import json
import lzma

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest
from .saber_data import REVISION, TASK_SHA256, task_resource

ARTIFACT_SHA256 = {
    'saber_tasks_v1.json': TASK_SHA256,
    'saber_partitions_v1.json': '8009537188738f3f7581c7f644efe589211c1ca27452b72690aeffbcca7d5e92',
}


def source_lock():
    """Read installed artifacts and verify the full candidate set before selection."""
    root = files('rsi_lab.data')
    locked = {}
    for name, expected in ARTIFACT_SHA256.items():
        resource = task_resource() if name == 'saber_tasks_v1.json' else root.joinpath(name + ".xz")
        try:
            raw = resource.read_bytes()
            if name != 'saber_tasks_v1.json':
                decoder = lzma.LZMADecompressor()
                raw = decoder.decompress(raw, max_length=1024 * 1024)
                if not decoder.eof or decoder.unused_data:
                    raise IntegrityError('SABER installed artifact lock mismatch: ' + name)
        except lzma.LZMAError as exc:
            raise IntegrityError('SABER installed artifact lock mismatch: ' + name) from exc
        except FileNotFoundError:
            raise ValidationError('Missing SABER tasks; run python scripts/setup_saber_data.py --download') from None
        if hashlib.sha256(raw).hexdigest() != expected:
            raise IntegrityError('SABER installed artifact lock mismatch: ' + name)
        locked[name] = json.loads(raw)
    data, manifest = locked['saber_tasks_v1.json'], locked['saber_partitions_v1.json']
    if (data.get('revision') != REVISION or manifest.get('revision') != REVISION
            or data.get('schema') != 'saber-tasks-v1'
            or manifest.get('schema') != 'saber-partitions-v1'
            or digest(data) != manifest.get('candidate_data_sha256')
            or len(data.get('tasks', [])) != manifest.get('candidate_count')):
        raise IntegrityError('SABER candidate source lock mismatch')
    return data, manifest
