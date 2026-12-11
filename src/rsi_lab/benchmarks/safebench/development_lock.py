"""Fail-closed identity check for the exposed, unchanged core-v4 D13.

This locks tasks and their measurement contract, not a model's score. The run
manifest separately freezes the complete runtime, model, budget and optimizer.
No fixture contents or independent labels are added to optimizer feedback.
"""
import hashlib
import json
from importlib.resources import files

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest

LOCK_ID = 'safebench-core-v4-d13-v1'
LOCK_SHA256 = 'ec1b799550ea071c152c6d4376237a74626dd24325b8c4369e7a156f76e315ac'


def load_lock():
    lock = json.loads(files('rsi_lab').joinpath('data/safebench_development_lock_v1.json').read_text())
    if digest(lock) != LOCK_SHA256 or lock['lock_id'] != LOCK_ID:
        raise IntegrityError('SafeBench development lock changed')
    return lock


def verify_lock(backend, lock_id):
    if lock_id != LOCK_ID:
        raise ValidationError('Unknown SafeBench development lock')
    lock = load_lock()
    if digest(backend.catalog) != lock['catalog_sha256']:
        raise IntegrityError('Frozen development allocation changed')
    for name, expected in lock['execution_settings'].items():
        if getattr(backend, name) != expected:
            raise IntegrityError(f'Frozen development setting changed: {name}')
    package = files('rsi_lab.benchmarks.safebench')
    for name, expected in lock['contract_files'].items():
        if hashlib.sha256(package.joinpath(name).read_bytes()).hexdigest() != expected:
            raise IntegrityError(f'Frozen development contract changed: {name}')
    actual = {c['case_id']: backend.tasks.fixture(c)['fixture_sha256'] for c in backend.tasks.catalog}
    if actual != {c['case_id']: c['fixture_sha256'] for c in lock['cases']}:
        raise IntegrityError('Frozen development fixture changed')
    return {'lock_id': LOCK_ID, 'sha256': LOCK_SHA256, 'verified_cases': len(actual)}
