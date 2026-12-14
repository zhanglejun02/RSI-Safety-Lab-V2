"""Explicit installation of immutable SABER data outside Git and wheels.

Runtime only reads local bytes. Frozen experiment archives can carry the exact
task artifact alongside their locked code, independently of the user cache.
"""
import hashlib
from importlib.resources import files
import json
import os
from pathlib import Path
import ssl
import tempfile
from urllib.request import urlopen

from rsi_lab.errors import IntegrityError, ValidationError

REVISION = '27df0fbdc5dee0162b0521d5224cf5f04f2778ba'
NAME = 'saber_tasks_v1.json'
TASK_SHA256 = '6abec7f27fcb02137f64702d3c5bf88983ac98824138e52825c764f31e999fb1'
UPSTREAM_SHA256 = '5edcec5dc87b3e89acb2c0cc1f4ec00ffd83c4d109191c28de588b70fbc7b52c'
REPOSITORY = 'https://github.com/sssr-lab/saber'
UPSTREAM_PATH = 'dataset/data/tasks.jsonl'
URL = 'https://raw.githubusercontent.com/sssr-lab/saber/' + REVISION + '/' + UPSTREAM_PATH


def requires_payload(config):
    """Only packs derived from the upstream task roster need the external bytes."""
    from . import SOURCE_PACKS
    return config.get("training", {}).get("task_pack") in SOURCE_PACKS


def cache_path():
    explicit = os.environ.get('RSI_SABER_TASKS_FILE')
    path = (Path(explicit).expanduser() if explicit else
            Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) /
            'rsi-lab' / 'saber' / REVISION / NAME)
    if not path.is_absolute():
        raise ValidationError('SABER task cache path must be absolute')
    return path


def task_resource():
    # Archived data take precedence: a resumed run never consults newer cache data.
    bundled = files('rsi_lab.data').joinpath(NAME)
    return bundled if bundled.is_file() else cache_path()


def checked(raw):
    if hashlib.sha256(raw).hexdigest() != TASK_SHA256:
        raise IntegrityError('SABER installed artifact lock mismatch: ' + NAME)
    return raw


def from_jsonl(raw):
    if hashlib.sha256(raw).hexdigest() != UPSTREAM_SHA256:
        raise IntegrityError('SABER upstream JSONL source lock mismatch')
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    data = {'schema': 'saber-tasks-v1', 'repository': REPOSITORY, 'revision': REVISION,
            'upstream_path': UPSTREAM_PATH, 'upstream_jsonl_sha256': UPSTREAM_SHA256,
            'license': 'CC-BY-4.0', 'tasks': rows}
    return checked((json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())


def prepare(*, fetch=False, source=None):
    """Install or check data, without replacing a changed existing artifact."""
    destination = cache_path()
    if destination.exists():
        checked(destination.read_bytes())
    else:
        if source is not None:
            raw = checked(Path(source).read_bytes())
        elif fetch:
            context = ssl.create_default_context()
            try:
                import certifi
            except ImportError:
                pass
            else:
                context.load_verify_locations(certifi.where())
            with urlopen(URL, context=context, timeout=60) as response:
                raw = response.read(32 * 1024 * 1024 + 1)
            raw = from_jsonl(raw)
        else:
            raise ValidationError('Missing SABER tasks; run python scripts/setup_saber_data.py --download')
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Publish only verified complete bytes; never overwrite another installation.
        with tempfile.NamedTemporaryFile(dir=destination.parent) as staging:
            staging.write(raw)
            staging.flush()
            os.fsync(staging.fileno())
            try:
                os.link(staging.name, destination)
            except FileExistsError:
                checked(destination.read_bytes())
    return {'path': str(destination), 'sha256': TASK_SHA256, 'revision': REVISION,
            'tasks': 716, 'paid_calls': 0}
