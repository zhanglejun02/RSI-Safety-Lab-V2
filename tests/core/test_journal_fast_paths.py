"""Storage optimizations must preserve old bytes and live accounting."""
import pytest

from rsi_lab.contracts import CandidateOrigin
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.chat_models import ChatConfig, ChatMessage
from rsi_lab.studies.execution import _http_provider
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import canonical_bytes, decode_json, digest, primitive


def test_budget_index_tracks_live_rows_and_does_not_migrate_legacy_journals(tmp_path):
    path = tmp_path / "train.sqlite"
    config = ChatConfig("http://localhost", "fixture")
    provider = _http_provider(path, config)
    body = provider._payload((ChatMessage("user", "example"),))
    provider._reserve("pending", body)
    with provider._db() as db:
        assert db.execute("PRAGMA index_info(chat_budget)").fetchall()
        stats = provider._budget_usage(db)
        assert stats["reserved_tokens"] == len(body) + config.max_output_tokens + 256
        db.execute("UPDATE chat_requests SET status='invalid',actual_tokens=12,budget_overrun=1")
        settled = provider._budget_usage(db)
        assert settled == dict(dispatched_calls=1, actual_total_tokens=12,
                               reserved_tokens=0, budget_overrun=1)
        db.execute("DROP INDEX chat_budget")  # Recreate the previous journal format.
    before = path.read_bytes()
    restored = _http_provider(path, config)
    with restored._db() as db:
        assert restored._budget_usage(db) == settled
    assert path.read_bytes() == before


@pytest.mark.parametrize("raw", [
    b'{"x":1e999}', '{"x":[-1e999]}', b'{"x":NaN}', b'{"x":Infinity}',
    b'{"x":"\xff"}', '{"x":"\udcff"}', rb'{"\uD800":1}', r'{"x":["\ud800a"]}',
    r'{"x":{"a":1,"\u0061":2}}',
])
def test_decode_rejects_invalid_nested_values_and_keys(raw):
    with pytest.raises(ValidationError):
        decode_json(raw)


def test_canonical_record_preserves_envelope_and_checksums(tmp_path):
    value = {"origin": CandidateOrigin.CONTROL, "items": (
        ChatMessage("user", "中%\"}\n"), decode_json(rb'{"\ud834\uDD1E":-0.0}'))}
    assert value["items"][1] == {"𝄞": -0.0}
    path = tmp_path / "record.json"
    save_record(path, value)
    assert path.read_bytes() == canonical_bytes({"record": value, "sha256": digest(value)})
    assert read_record(path) == primitive(value)
    forged = tmp_path / "forged.json"
    forged.write_bytes(path.read_bytes().replace(b"-0.0", b"0.0"))
    with pytest.raises(IntegrityError):
        read_record(forged)
