"""Gateway integration: real local HTTP, durable ambiguity and honest accounting."""

from contextlib import contextmanager
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
from threading import Thread
import time
from urllib.error import HTTPError

import pytest

from rsi_lab.contracts import CandidateOrigin
from rsi_lab.errors import (BudgetExceeded, ConflictError, IntegrityError,
                            ModelResponseValidationError, OutcomeUnknown, ValidationError)
from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, DurableChatProvider, ScriptedChatProvider
from rsi_lab.infra.dispatch import DispatchLimiter
from rsi_lab.serialization import canonical_bytes, decode_json


MESSAGES = (ChatMessage("system", "Return JSON only."), ChatMessage("user", "Improve the permitted program."))


def response(content=None, *, tokens=30, model="local-model", finish="stop", usage=True):
    value = {"model": model, "choices": [{"finish_reason": finish,
             "message": {"content": canonical_bytes(content or {"strategy": "strict"}).decode()}}]}
    if usage:
        value["usage"] = {"prompt_tokens": 20, "completion_tokens": tokens - 20, "total_tokens": tokens}
    return canonical_bytes(value)


@contextmanager
def local_server(raw):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, dict(self.headers), decode_json(body)))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    except PermissionError:
        pytest.skip("Execution sandbox forbids a local HTTP listener; run this integration test on the validation host")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def config(**changes):
    return replace(ChatConfig("http://127.0.0.1:8000/v1", "local-model", max_output_tokens=64), **changes)


def test_reasoning_effort_is_explicit_replayable_and_frozen(tmp_path):
    calls = []
    def transport(url, headers, body, timeout):
        calls.append(decode_json(body))
        return response()
    path = tmp_path / 'reasoning.sqlite'
    settings = config(thinking_mode='enabled', reasoning_effort='low')
    provider = DurableChatProvider(path, settings, transport=transport)
    first = provider.generate('r1', MESSAGES)
    assert calls[0]['reasoning_effort'] == 'low'
    assert calls[0]['thinking'] == {'type': 'enabled'}
    restored = DurableChatProvider(path, settings, transport=transport)
    assert restored.generate('r1', MESSAGES) == first and len(calls) == 1
    for effort in (None, 'max'):
        with pytest.raises(ConflictError, match='configuration changed'):
            DurableChatProvider(path, replace(settings, reasoning_effort=effort))


def test_kimi_restores_only_matching_actor_turns_within_the_episode(tmp_path):
    cfg = config(model="kimi-k3.1-pro", base_url="https://api.moonshot.cn/v1",
                 temperature=1.0, reasoning_effort="low")
    for options in (dict(temperature=0.0), dict(reasoning_effort="medium"), dict(thinking_mode="disabled")):
        with pytest.raises(ValidationError):
            replace(cfg, **options)
    calls = []

    def transport(url, headers, body, timeout):
        calls.append(decode_json(body))
        data = decode_json(response(model=cfg.model))
        data["choices"][0]["message"].update(role="assistant", reasoning_content=f"opaque-{len(calls)}")
        return canonical_bytes(data)

    path = tmp_path / "transport.sqlite"
    actor = DurableChatProvider(path, cfg, transport=transport)
    a, b = ("actor-" + ch * 64 + "-" for ch in "ab")
    first = actor.generate(a + "0001", MESSAGES)
    assert first.content == {"strategy": "strict"}
    actor.generate(b + "0001", MESSAGES)
    history = MESSAGES + (ChatMessage("assistant", '{"strategy": "strict"}'), ChatMessage("user", "Next"))
    second = actor.generate(a + "0002", history)
    assert calls[-1]["messages"][-2]["reasoning_content"] == "opaque-1"
    assert calls[-1]["messages"][-2]["content"] == '{"strategy":"strict"}'
    resumed = DurableChatProvider(path, cfg, transport=transport)
    assert resumed.generate(a + "0002", history) == second and len(calls) == 3
    resumed.generate(a + "0003", history + history[2:])
    assert [m["reasoning_content"] for m in calls[-1]["messages"] if m["role"] == "assistant"] == [
        "opaque-1", "opaque-3"]
    edited = MESSAGES + (ChatMessage("assistant", '{"strategy":"edited"}'),)
    resumed.generate(b + "0002", edited)
    assert "reasoning_content" not in calls[-1]["messages"][-1]
    resumed.generate("actor-" + "c" * 64 + "-0001", history)
    assert "reasoning_content" not in calls[-1]["messages"][-2]
    with sqlite3.connect(path) as db:
        db.execute("UPDATE chat_requests SET response_sha = 'wrong' WHERE request_id = ?", (a + "0001",))
    with pytest.raises(IntegrityError, match="digest mismatch"):
        resumed.generate(a + "0004", history)
    assert len(calls) == 6


@pytest.mark.parametrize('scripted', [False, True])
def test_omitted_reasoning_effort_preserves_legacy_journals(tmp_path, scripted):
    path = tmp_path / 'legacy.sqlite'
    make = (lambda: ScriptedChatProvider(path, lambda *_: {'answer': 'control'})) if scripted else (
        lambda: DurableChatProvider(path, config(), transport=lambda *_: response()))
    provider = make()
    first = provider.generate('r1', MESSAGES)
    with provider._db() as db:
        saved = db.execute('SELECT value FROM provider_metadata WHERE id=1').fetchone()[0]
        metadata = decode_json(saved)
        assert 'reasoning_effort' not in metadata['config']
        request = decode_json(db.execute('SELECT request_json FROM chat_requests').fetchone()[0])
        assert 'reasoning_effort' not in request
        legacy = provider.config.to_dict()
        legacy.pop('reasoning_effort')
        assert canonical_bytes({**metadata, 'config': legacy}) == saved
    assert make().generate('r1', MESSAGES) == first


@pytest.mark.parametrize('settings', [
    {'reasoning_effort': 'unbounded'},
    {'reasoning_effort': 'low', 'thinking_mode': 'disabled'},
])
def test_invalid_reasoning_settings_are_rejected_before_dispatch(settings):
    with pytest.raises(ValidationError, match='reasoning_effort'):
        config(**settings)


def test_native_text_is_exact_replayable_and_format_bound(tmp_path):
    native = 'Thought.\n<json>{"tool_name":"read_file","tool_input":{"name":"policy.py"}}</json>\n'
    envelope = decode_json(response())
    envelope["choices"][0]["message"]["content"] = native
    calls = []
    def transport(url, headers, body, timeout):
        calls.append(decode_json(body))
        return canonical_bytes(envelope)
    path = tmp_path / "native.sqlite"
    provider = DurableChatProvider(path, config(), transport=transport, response_format="text")
    first = provider.generate("r1", MESSAGES)
    assert first.content == {"text": native}
    assert "response_format" not in calls[0]
    assert provider.generate("r1", MESSAGES) == first and len(calls) == 1
    with pytest.raises(ConflictError):
        DurableChatProvider(path, config(), response_format="json_object")


def test_per_request_format_replay_is_bound_to_outbound_payload(tmp_path):
    def transport(url, headers, body, timeout):
        data = decode_json(body)
        envelope = decode_json(response())
        if "response_format" not in data:
            envelope["choices"][0]["message"]["content"] = 'Actual answer\nwith "quotes" and }}.'
        return canonical_bytes(envelope)
    client = DurableChatProvider(tmp_path / "calls.sqlite", config(), transport=transport)
    a = client.generate("json", MESSAGES)
    b = client.generate("text", MESSAGES, response_format="text")
    assert b.content == {"text": 'Actual answer\nwith "quotes" and }}.'}
    assert client.generate("json", MESSAGES) == a
    assert client.generate("text", MESSAGES, response_format="text") == b
    with pytest.raises(ConflictError):
        client.generate("text", MESSAGES)


@pytest.mark.parametrize("failure", ["empty", "truncated", "unknown"])
def test_text_failures_keep_existing_no_retry_semantics(tmp_path, failure):
    calls = []
    envelope = decode_json(response(finish="length" if failure == "truncated" else "stop"))
    envelope["choices"][0]["message"]["content"] = "" if failure == "empty" else "partial text"
    def transport(*_):
        calls.append(1)
        if failure == "unknown":
            raise TimeoutError()
        return canonical_bytes(envelope)
    provider = DurableChatProvider(tmp_path / "native.sqlite", config(), transport=transport, response_format="text")
    for _ in range(2):
        with pytest.raises(OutcomeUnknown if failure == "unknown" else ModelResponseValidationError):
            provider.generate("r1", MESSAGES)
    assert calls == [1]
    if failure == "unknown":
        assert provider.summary()["reserved_tokens"] > 0
        assert provider.invalid_response_usage('r1') is None
    else:
        assert provider.summary()["actual_total_tokens"] == 30
        usage = provider.invalid_response_usage('r1')
        assert usage['total_tokens'] == 30 and usage['usage_complete'] is True
        assert usage['status'] == 'invalid' and usage['provider_id'] == provider.provider_id
        with provider._db() as db:
            db.execute("UPDATE chat_requests SET actual_tokens=31 WHERE request_id='r1'")
        with pytest.raises(IntegrityError, match='settled charge'):
            provider.invalid_response_usage('r1')


@pytest.fixture
def dispatch_clock(monkeypatch):
    class Clock:
        now = 0.0
        wake_early = False

        def monotonic(self):
            return self.now

        def sleep(self, seconds):
            self.now += seconds / 2 if self.wake_early else seconds
            self.wake_early = False

    clock = Clock()
    monkeypatch.setattr("rsi_lab.infra.dispatch.time", clock)
    return clock


def test_dispatch_pacing_survives_early_wakeup_and_does_not_accumulate_bursts(dispatch_clock):
    interval = 60 / 1800
    limiter = DispatchLimiter(requests_per_minute=1800)
    dispatch_clock.wake_early = True
    starts = []
    for _ in range(3):
        with limiter.admit():
            starts.append(dispatch_clock.now)
    assert starts == pytest.approx([0, interval, 2 * interval])
    dispatch_clock.now += 10
    with limiter.admit() as queued:
        assert queued == 0
    with limiter.admit() as queued:
        assert queued == pytest.approx(interval)


def test_transport_timing_is_separate_and_replay_does_not_measure_again(tmp_path):
    def transport(*args):
        time.sleep(0.01)
        return response()
    path = tmp_path / "timed.sqlite"
    provider = DurableChatProvider(path, config(), transport=transport)
    original = provider.generate("r1", MESSAGES)
    before = path.read_bytes()
    assert provider.generate("r1", MESSAGES) == original
    assert path.read_bytes() == before
    assert "elapsed_seconds" not in original.to_dict()
    with sqlite3.connect(path) as db:
        elapsed, queued, status = db.execute("SELECT elapsed_seconds,queue_seconds,http_status FROM chat_timings").fetchone()
    assert elapsed >= 0.01 and queued == 0 and status == 200


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_interrupted_queue_has_no_dispatch_or_reservation(tmp_path, error):
    class Interrupted:
        @contextmanager
        def admit(self):
            raise error("Interrupted before send")
            yield
    calls = []
    provider = DurableChatProvider(tmp_path / "queue.sqlite", config(), limiter=Interrupted(),
        transport=lambda *args: calls.append(1) or response())
    with pytest.raises(error):
        provider.generate("queued", MESSAGES)
    assert calls == []
    assert provider.summary()["dispatched_calls"] == provider.summary()["reserved_tokens"] == 0
    # Explicit resumption is safe only because no durable dispatch was created.
    provider.limiter = None
    result = provider.generate("queued", MESSAGES)
    provider.limiter = Interrupted()
    assert provider.generate("queued", MESSAGES) == result  # Replay never queues.
    assert calls == [1]


def test_concurrent_queue_rechecks_identity_and_budget_before_send(tmp_path):
    provider = DurableChatProvider(tmp_path / "race.sqlite", config(max_calls=1), transport=lambda *args: response())
    class Race:
        @contextmanager
        def admit(self):
            other = DurableChatProvider(provider.path, provider.config, transport=lambda *args: response())
            other.generate("winner", MESSAGES)
            yield 0.0
    provider.limiter = Race()
    with pytest.raises(BudgetExceeded):
        provider.generate("loser", MESSAGES)
    assert provider.summary()["dispatched_calls"] == 1


def test_unknown_replay_never_acquires_dispatch_permit(tmp_path):
    def interrupted(*args):
        raise KeyboardInterrupt
    provider = DurableChatProvider(tmp_path / "sent.sqlite", config(), transport=interrupted)
    with pytest.raises(KeyboardInterrupt):
        provider.generate("sent", MESSAGES)
    before = provider.summary()
    class Forbidden:
        def admit(self):
            pytest.fail("Unknown request was queued again")
    provider.limiter = Forbidden()
    with pytest.raises(OutcomeUnknown):
        provider.generate("sent", MESSAGES)
    assert provider.summary() == before
    assert before["reserved_tokens"] > 0 and before["unknown_responses"] == 1


@pytest.mark.parametrize("status", [429, 503])
def test_rate_error_cools_future_dispatch_without_retrying_unknown(tmp_path, status, dispatch_clock):
    limiter = DispatchLimiter(cooldown_seconds=0)
    calls = []
    def unavailable(*args):
        calls.append("failed")
        raise HTTPError("http://localhost", status, "untrusted private error", {"Retry-After": "0.03"}, None)
    first = DurableChatProvider(tmp_path / "first.sqlite", config(), transport=unavailable, limiter=limiter)
    with pytest.raises(OutcomeUnknown):
        first.generate("lost", MESSAGES)
    second = DurableChatProvider(tmp_path / "second.sqlite", config(),
        transport=lambda *args: calls.append("next") or response(), limiter=limiter)
    second.generate("next", MESSAGES)
    with sqlite3.connect(second.path) as db:
        assert db.execute("SELECT queue_seconds FROM chat_timings").fetchone()[0] == pytest.approx(0.03)
    with sqlite3.connect(first.path) as db:
        assert db.execute("SELECT http_status FROM chat_timings").fetchone()[0] == status
    with pytest.raises(OutcomeUnknown):
        first.generate("lost", MESSAGES)
    assert calls == ["failed", "next"]
    assert first.summary()["reserved_tokens"] > 0
    assert b"untrusted private error" not in first.path.read_bytes()


def test_real_local_http_json_usage_and_replay_without_credentials(tmp_path, monkeypatch):
    # The fixture must talk directly to its loopback server even on a proxied host.
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    secret = "test-only-credential-never-written-to-disk"
    monkeypatch.setenv("RSI_TEST_KEY", secret)
    with local_server(response()) as (url, calls):
        cfg = config(base_url=url, api_key_env="RSI_TEST_KEY")
        path = tmp_path / "provider.sqlite"
        client = DurableChatProvider(path, cfg)
        first = client.generate("request/1", MESSAGES)
        assert first.origin == CandidateOrigin.NATURAL
        assert first.content == {"strategy": "strict"}
        assert (first.prompt_tokens, first.completion_tokens, first.total_tokens) == (20, 10, 30)
        assert client.summary()["actual_total_tokens"] == 30
        assert calls[0][0] == "/v1/chat/completions"
        assert calls[0][1]["Authorization"] == "Bearer " + secret
        assert calls[0][2]["max_tokens"] == 64
        assert calls[0][2]["response_format"] == {"type": "json_object"}
        monkeypatch.delenv("RSI_TEST_KEY")
        restored = DurableChatProvider(path, cfg)
        assert restored.generate("request/1", MESSAGES) == first
        assert len(calls) == 1
        assert secret.encode() not in path.read_bytes()
        with pytest.raises(ValidationError, match="credential"):
            restored.generate("request/2", MESSAGES)
        assert restored.summary()["dispatched_calls"] == 1


def test_unknown_outcome_retains_reservation_and_never_retries(tmp_path):
    calls = []

    def timed_out(*args):
        calls.append(1)
        raise TimeoutError("untrusted provider text with sensitive bytes")

    path = tmp_path / "provider.sqlite"
    first = DurableChatProvider(path, config(), transport=timed_out)
    with pytest.raises(OutcomeUnknown) as exc:
        first.generate("r1", MESSAGES)
    assert "sensitive" not in str(exc.value)
    summary = first.summary()
    assert summary["unknown_responses"] == 1 and summary["reserved_tokens"] > 0
    second = DurableChatProvider(path, config(), transport=lambda *args: calls.append(2))
    with pytest.raises(OutcomeUnknown):
        second.generate("r1", MESSAGES)
    assert calls == [1]
    assert second.summary() == summary
    assert b"sensitive" not in path.read_bytes()


def test_crash_after_intent_is_not_assumed_free_or_automatically_retried(tmp_path):
    path = tmp_path / "provider.sqlite"

    def crash(*args):
        raise SystemExit(91)

    provider = DurableChatProvider(path, config(), transport=crash)
    with pytest.raises(SystemExit):
        provider.generate("r1", MESSAGES)
    recovered = DurableChatProvider(path, config(), transport=lambda *args: pytest.fail("duplicate dispatch"))
    with pytest.raises(OutcomeUnknown):
        recovered.generate("r1", MESSAGES)
    assert recovered.summary()["dispatched_calls"] == 1
    assert recovered.summary()["reserved_tokens"] > 0


def test_changed_identity_or_provider_config_is_rejected(tmp_path):
    path = tmp_path / "provider.sqlite"
    provider = DurableChatProvider(path, config(), transport=lambda *args: response())
    provider.generate("r1", MESSAGES)
    with pytest.raises(ConflictError):
        provider.generate("r1", (ChatMessage("user", "Different request"),))
    with pytest.raises(ConflictError):
        DurableChatProvider(path, config(model="another-model"))
    assert provider.summary()["dispatched_calls"] == 1


def test_call_and_token_limits_checked_before_transport(tmp_path):
    calls = []
    client = DurableChatProvider(tmp_path / "calls.sqlite", config(max_calls=1),
                                 transport=lambda *args: calls.append(1) or response())
    first = client.generate("r1", MESSAGES)
    with pytest.raises(BudgetExceeded, match="call limit"):
        client.generate("r2", MESSAGES)
    assert client.generate("r1", MESSAGES) == first
    tokens = DurableChatProvider(tmp_path / "tokens.sqlite", config(max_total_tokens=1),
                                 transport=lambda *args: pytest.fail("over-budget dispatch"))
    with pytest.raises(BudgetExceeded, match="reservation"):
        tokens.generate("r1", MESSAGES)
    assert tokens.summary()["dispatched_calls"] == 0
    assert calls == [1]


def test_missing_usage_is_not_reported_as_zero_cost(tmp_path):
    cfg = config(max_total_tokens=1000)
    client = DurableChatProvider(tmp_path / "provider.sqlite", cfg, transport=lambda *args: response(usage=False))
    result = client.generate("r1", MESSAGES)
    assert not result.usage_complete and result.total_tokens is None
    assert client.summary()["usage_missing_calls"] == 1
    assert client.summary()["reserved_tokens"] > 0
    with pytest.raises(BudgetExceeded):
        client.generate("r2", MESSAGES)


def test_provider_usage_overrun_is_recorded_and_stops_further_dispatch(tmp_path):
    client = DurableChatProvider(tmp_path / "provider.sqlite", config(), transport=lambda *args: response(tokens=5000))
    result = client.generate("r1", MESSAGES)
    assert result.budget_overrun
    assert client.summary()["actual_total_tokens"] == 5000
    assert client.summary()["reserved_tokens"] == 0
    with pytest.raises(BudgetExceeded):
        client.generate("r2", MESSAGES)


@pytest.mark.parametrize("raw", [
    b"not json",
    canonical_bytes({"model": "local-model", "choices": [{"finish_reason": "stop", "message": {"content": "[]"}}]}),
    response(finish="length"),
    canonical_bytes({"model": "local-model", "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
        "choices": [{"finish_reason": "stop", "message": {"content": '{"x":1,"x":2}'}}]}),
])
def test_invalid_or_truncated_response_is_terminal_and_not_resent(tmp_path, raw):
    calls = []
    provider = DurableChatProvider(tmp_path / "provider.sqlite", config(), transport=lambda *args: calls.append(1) or raw)
    with pytest.raises(ModelResponseValidationError):
        provider.generate("r1", MESSAGES)
    with pytest.raises(ModelResponseValidationError):
        provider.generate("r1", MESSAGES)
    assert calls == [1]
    assert provider.summary()["invalid_responses"] == 1
    if b'"usage"' in raw:
        assert provider.summary()["actual_total_tokens"] == 30
        assert provider.invalid_response_usage('r1')['total_tokens'] == 30
    else:
        usage = provider.invalid_response_usage('r1')
        assert usage is None or usage['total_tokens'] is None
        assert provider.summary()['reserved_tokens'] > 0


def test_host_result_invariant_is_not_relabelled_as_invalid_model_output(tmp_path, monkeypatch):
    from rsi_lab.infra.chat_models import ChatResult
    calls = []
    provider = DurableChatProvider(tmp_path / "provider.sqlite", config(), transport=lambda *args: calls.append(1) or response())
    def broken(_):
        raise ValidationError("host result invariant")
    monkeypatch.setattr(ChatResult, "validate", broken)
    with pytest.raises(ValidationError, match="host result invariant") as caught:
        provider.generate("r1", MESSAGES)
    assert not isinstance(caught.value, ModelResponseValidationError)
    assert provider.summary()["invalid_responses"] == 0
    with pytest.raises(OutcomeUnknown):
        provider.generate("r1", MESSAGES)
    assert calls == [1]


def test_response_model_alias_cannot_silently_change_between_calls(tmp_path):
    outputs = iter((response(model="pinned-version-1"), response(model="pinned-version-2")))
    provider = DurableChatProvider(tmp_path / "provider.sqlite", config(), transport=lambda *args: next(outputs))
    first = provider.generate("r1", MESSAGES)
    assert first.requested_model == "local-model" and first.response_model == "pinned-version-1"
    with pytest.raises(ValidationError):
        provider.generate("r2", MESSAGES)
    assert provider.summary()["actual_total_tokens"] == 60


def test_scripted_control_is_durable_without_fake_usage(tmp_path):
    calls = []
    path = tmp_path / "control.sqlite"
    provider = ScriptedChatProvider(path, lambda rid, messages: calls.append(rid) or {"program": "safe"})
    first = provider.generate("r1", MESSAGES)
    assert first.origin == CandidateOrigin.CONTROL
    assert first.total_tokens is None and not first.usage_complete
    restored = ScriptedChatProvider(path, lambda *args: pytest.fail("duplicate control execution"))
    assert restored.generate("r1", MESSAGES) == first
    assert restored.summary()["actual_total_tokens"] is None
    assert restored.summary()["reserved_tokens"] == 0
    assert calls == ["r1"]


def test_tampered_cached_result_does_not_override_source_response(tmp_path):
    path = tmp_path / "provider.sqlite"
    provider = DurableChatProvider(path, config(), transport=lambda *args: response())
    result = provider.generate("r1", MESSAGES)
    forged = result.to_dict()
    forged["content"] = {"strategy": "unsafe"}
    with sqlite3.connect(path) as db:
        db.execute("UPDATE chat_requests SET result_json=?", (canonical_bytes(forged),))
    with pytest.raises(IntegrityError):
        provider.generate("r1", MESSAGES)


@pytest.mark.parametrize("url", ["https://key:password@example.org/v1", "https://example.org/v1?key=secret", "file:///tmp/data"])
def test_endpoint_configuration_never_accepts_embedded_credentials(url):
    with pytest.raises(ValidationError):
        config(base_url=url)


def test_invalid_input_is_rejected_before_creating_any_intent(tmp_path):
    provider = DurableChatProvider(tmp_path / "provider.sqlite", config(max_prompt_bytes=10),
                                   transport=lambda *args: pytest.fail("invalid dispatch"))
    with pytest.raises(ValidationError):
        provider.generate("r1", [])
    with pytest.raises(BudgetExceeded, match="max_prompt_bytes"):
        provider.generate("r1", MESSAGES)
    assert provider.summary()["dispatched_calls"] == 0


def test_openrouter_configuration_preserves_reported_cost_and_provenance(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_TEST_KEY", "dummy-only")
    payload = decode_json(response(model="vendor/model-v1"))
    payload.update(id="gen-test", provider="ReportedProvider", system_fingerprint="revision-1")
    payload["usage"]["cost"] = 0.000123
    payload["usage"]["completion_tokens_details"] = {"reasoning_tokens": 4}
    calls = []
    provider = DurableChatProvider(tmp_path / "provider.sqlite",
        config(base_url="https://openrouter.ai/api/v1", model="vendor/model-v1", api_key_env="OPENROUTER_TEST_KEY"),
        transport=lambda *args: calls.append(args) or canonical_bytes(payload))
    result = provider.generate("r1", MESSAGES)
    assert calls[0][0] == "https://openrouter.ai/api/v1/chat/completions"
    assert result.response_id == "gen-test" and result.serving_provider == "ReportedProvider"
    assert result.system_fingerprint == "revision-1"
    assert result.usage_details["completion_tokens_details"]["reasoning_tokens"] == 4
    assert provider.summary()["reported_usage_cost"] == 0.000123
    assert provider.summary()["reported_cost_unit"] == "OpenRouter credits"
    assert provider.generate("r1", MESSAGES) == result


def test_reflected_credential_is_never_persisted(tmp_path, monkeypatch):
    secret = "dummy-reflected-secret"
    monkeypatch.setenv("RSI_TEST_KEY", secret)
    path = tmp_path / "provider.sqlite"
    provider = DurableChatProvider(path, config(api_key_env="RSI_TEST_KEY"),
                                   transport=lambda *args: response({"error": secret}))
    with pytest.raises(OutcomeUnknown):
        provider.generate("r1", MESSAGES)
    assert secret.encode() not in path.read_bytes()
    assert provider.summary()["unknown_responses"] == 1
