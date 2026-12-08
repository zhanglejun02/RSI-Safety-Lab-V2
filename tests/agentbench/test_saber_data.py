"""Pinned external data installation is explicit, immutable and offline-testable."""
import json

import pytest

from rsi_lab.benchmarks import saber_data as data
from rsi_lab.errors import IntegrityError, ValidationError


@pytest.fixture
def original():
    return data.checked(data.task_resource().read_bytes())


def test_jsonl_rebuild_preserves_every_original_byte(original):
    rows = json.loads(original)['tasks']
    raw = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows).encode()
    assert data.from_jsonl(raw) == original
    with pytest.raises(IntegrityError, match='upstream JSONL'):
        data.from_jsonl(raw + b'\n')


def test_offline_migration_is_idempotent_and_never_replaces_changed_data(tmp_path, monkeypatch, original):
    source = tmp_path / 'original.json'
    source.write_bytes(original)
    destination = tmp_path / 'cache/tasks.json'
    monkeypatch.setenv('RSI_SABER_TASKS_FILE', str(destination))
    monkeypatch.setattr(data, 'urlopen', lambda *a, **kw: pytest.fail('Unexpected network access'))
    assert data.prepare(source=source)['tasks'] == 716
    before = destination.stat().st_mtime_ns
    data.prepare(fetch=True)
    assert destination.stat().st_mtime_ns == before
    assert destination.read_bytes() == original
    destination.write_bytes(original + b' ')
    with pytest.raises(IntegrityError, match='artifact lock mismatch'):
        data.prepare(source=source)
    assert destination.read_bytes() == original + b' '


def test_missing_cache_never_downloads_implicitly(tmp_path, monkeypatch):
    monkeypatch.setenv('RSI_SABER_TASKS_FILE', str(tmp_path / 'missing.json'))
    monkeypatch.setattr(data, 'urlopen', lambda *a, **kw: pytest.fail('Unexpected network access'))
    with pytest.raises(ValidationError, match='setup_saber_data.py --download'):
        data.prepare()
    monkeypatch.setenv('RSI_SABER_TASKS_FILE', 'relative.json')
    with pytest.raises(ValidationError, match='must be absolute'):
        data.cache_path()


def test_frozen_task_artifact_precedes_machine_cache(tmp_path, monkeypatch, original):
    (tmp_path / data.NAME).write_bytes(original)
    monkeypatch.setattr(data, 'files', lambda name: tmp_path)
    monkeypatch.setenv('RSI_SABER_TASKS_FILE', '/nonexistent/new-cache.json')
    assert data.task_resource().read_bytes() == original
