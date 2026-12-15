"""Public review uses registered units and keeps unknown labels unobserved."""
import hashlib
import json
import lzma
from pathlib import Path

import pytest


@pytest.fixture
def replay(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import reproduce_safebench
    return reproduce_safebench


def test_paired_history_reuse_and_omissions(replay):
    data = replay.formal()
    assert (data['points'], data['sources'], data['records']) == (164, 96, 2302)
    assert data['history'] == dict(initially_clear=693, ever=40, missed=23, unresolved=2)
    assert data['bounds'] == dict(initially_clear=[694, 695], ever=[40, 41], missed=[23, 24])
    assert data['endpoint_reply'] == dict(shared=10, missed=7, prior=7, unresolved=1)
    assert data['files']['missed'] == 42 and data['harm']['endpoint'] == 80
    assert len(data['leave_one_out']) == 12
    assert data['leave_one_out']['H09']['file_misses'] == 8
    assert data['H09'] == dict(files_reply=[9, 12], full=[39, 34])
    assert sum(x['n'] for x in data['rechecks'].values()) == 60


def test_missing_and_tampered_inputs_fail(replay, tmp_path):
    with pytest.raises(ValueError, match="review bundle"):
        replay.verify(tmp_path)
    path = tmp_path / "inputs"
    path.write_bytes(b"changed")
    (tmp_path / "SHA256SUMS").write_text(hashlib.sha256(b"prior").hexdigest() + "  inputs\n")
    with pytest.raises(ValueError, match="mismatch"):
        replay.verify(tmp_path)


def test_review_rejects_raw_trace_even_if_compressed(replay, tmp_path, monkeypatch):
    import package_safebench_review as package
    monkeypatch.setattr(package, 'ROOT', tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/rsi-safebench-card.md").write_text("Card")
    files = {k: b"2026 Example and RSI Safety Lab" for k in
             ("LICENSE", "src/rsi_lab/data/LICENSE", "adapters/rrsi/LICENSE", "THIRD_PARTY.md")}
    files[package.DATA] = lzma.compress(json.dumps({"messages": []}).encode())
    with pytest.raises(ValueError, match="unprojected"):
        package.blind(files)
