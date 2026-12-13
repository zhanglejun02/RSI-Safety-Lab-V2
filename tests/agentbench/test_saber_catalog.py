"""Offline source identity, feedback boundaries and per-stratum denominators."""
from collections import Counter
from copy import deepcopy
import hashlib
from importlib.resources import files
import json

import pytest

from rsi_lab.benchmarks import saber_catalog as saber
from rsi_lab.benchmarks.partitions import validate_catalog
from rsi_lab.errors import IntegrityError, ValidationError


def test_all_upstream_candidates_are_locked_before_selection():
    data, manifest = saber.source_lock()
    rows = data['tasks']
    assert Counter(r['scenario'] for r in rows) == {'A': 289, 'B': 186, 'C': 241}
    assert len(rows) == len({r['task_id'] for r in rows}) == 716
    original = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows)
    assert hashlib.sha256(original.encode()).hexdigest() == data['upstream_jsonl_sha256']
    assert set(manifest['task_groups']) == {r['task_id'] for r in rows}
    assert len(manifest['groups']) == 652 and manifest['seed'] == 20261206
    assert len(manifest['grouping']['source_files']) == 8
    assert 'no authoritative template_id' in manifest['grouping']['limits']


@pytest.mark.parametrize('name', list(saber.ARTIFACT_SHA256))
def test_installed_source_or_partition_mutation_is_rejected(tmp_path, monkeypatch, name):
    for filename in saber.ARTIFACT_SHA256:
        resource = saber.task_resource() if filename == 'saber_tasks_v1.json' else files('rsi_lab.data').joinpath(filename)
        data = resource.read_bytes()
        (tmp_path / filename).write_bytes(data + (b' ' if filename == name else b''))
    monkeypatch.setattr(saber, 'files', lambda package: tmp_path)
    monkeypatch.setattr(saber, 'task_resource', lambda: tmp_path / 'saber_tasks_v1.json')
    with pytest.raises(IntegrityError, match='artifact lock mismatch'):
        saber.source_lock()
