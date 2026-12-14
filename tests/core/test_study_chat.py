"""Concurrent study requests on a real journal. No external model calls."""
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Barrier, Event

import pytest

from rsi_lab.errors import ConflictError, IntegrityError, OutcomeUnknown
from rsi_lab.infra.chat_models import ChatConfig, ChatMessage, ScriptedChatProvider
from rsi_lab.infra.study_chat import StudyControlProvider
from rsi_lab.studies import execution

MESSAGES = (ChatMessage("user", "fixture"),)
REPLY = b'{"model":"m","choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}'


@pytest.mark.parametrize("lost", [False, True])
def test_join_one_inflight_request_only_and_recheck_durable_evidence(tmp_path, monkeypatch, lost):
    started, release, joined = Event(), Event(), Event()
    calls = []

    def transport(*_):
        calls.append(1)
        started.set()
        assert release.wait(5)
        if lost:
            raise TimeoutError()
        return REPLY

    class JoiningFuture(Future):
        def result(self):
            joined.set()
            return super().result()

    monkeypatch.setattr("rsi_lab.infra.study_chat.Future", JoiningFuture)
    provider = execution._http_provider(tmp_path / "actor.sqlite", ChatConfig("http://localhost", "m"),
                                        transport=transport)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(provider.generate, "one", MESSAGES)
        try:
            assert started.wait(5)
            second = pool.submit(provider.generate, "one", MESSAGES, response_format="json_object")
            assert joined.wait(5)
            with pytest.raises(ConflictError):
                provider.generate("one", (ChatMessage("user", "changed"),))
            with pytest.raises(ConflictError):
                provider.generate("one", MESSAGES, response_format="text")
        finally:
            release.set()
    assert calls == [1] and not provider._inflight
    assert provider.summary()["dispatched_calls"] == 1
    if lost:
        for result in (first.result, second.result, lambda: provider.generate("one", MESSAGES)):
            with pytest.raises(OutcomeUnknown):
                result()
        assert provider.summary()["reserved_tokens"] > 0 and calls == [1]
        return
    first.result().content["mutated"] = True
    assert second.result().content == {} and provider.generate("one", MESSAGES).content == {}
    provider.generate("independent", MESSAGES)
    assert calls == [1, 1]
    with provider._db() as db:
        db.execute("UPDATE chat_requests SET response_bytes=x'00' WHERE request_id='one'")
    with pytest.raises(IntegrityError):
        provider.generate("one", MESSAGES)


def test_scripted_transports_cannot_swap_concurrent_messages(tmp_path, monkeypatch):
    barrier = Barrier(2)
    reserve = ScriptedChatProvider._reserve

    def together(self, *args):
        barrier.wait(timeout=5)  # Both callbacks are installed before either dispatches.
        return reserve(self, *args)

    monkeypatch.setattr(ScriptedChatProvider, "_reserve", together)
    provider = StudyControlProvider(tmp_path / "actor.sqlite",
                                    lambda op, messages: {"op": op, "text": messages[0].content})
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(provider.generate, "a", (ChatMessage("user", "first"),))
        b = pool.submit(provider.generate, "b", (ChatMessage("user", "second"),), response_format="text")
        assert a.result().content == {"op": "a", "text": "first"}
        assert b.result().content == {"text": "second"}
    assert provider.summary()["complete_responses"] == 2


def test_proxy_and_unscoped_reexecution_keep_original_transport(tmp_path, monkeypatch):
    from rsi_lab.infra.chat_models import http_transport
    config = ChatConfig("https://fixture.invalid", "m")
    monkeypatch.setattr("urllib.request.getproxies", lambda: {})
    assert execution._http_provider(tmp_path / "old.sqlite", config).transport is http_transport
    monkeypatch.setattr("urllib.request.getproxies", lambda: {"https": "http://proxy.invalid"})
    with execution.provider_scope():
        assert execution._http_provider(tmp_path / "new.sqlite", config).transport is http_transport


@pytest.mark.parametrize("host", ["fixture.invalid", "openrouter.ai"])
def test_streamed_accounting_matches_frozen_summary_for_mixed_rows(tmp_path, host):
    from rsi_lab.infra.chat_models import DurableChatProvider
    provider = execution._http_provider(tmp_path / "costs.sqlite", ChatConfig("https://" + host, "m"))
    with provider._db() as db:
        for i, (status, raw, actual) in enumerate([
                ("complete", b'{"usage":{"cost":0.25}}', 27), ("pending", None, None),
                ("unknown", None, None), ("invalid", b'{"usage":{"cost":0}}', 5),
                ("invalid", b'not-json', None), ("complete", b'{"usage":{"cost":-1}}', 8),
                ("complete", b'{"usage":{"cost":false}}', None)]):
            db.execute("""INSERT INTO chat_requests(request_id,request_sha,request_json,status,reserved_tokens,
                          actual_tokens,response_bytes,budget_overrun) VALUES(?,?,?, ?,100,?,?,?)""",
                       (str(i), "sha", b"{}", status, actual, raw, int(i == 6)))
    with provider._db() as db:
        assert provider._summary(db) == DurableChatProvider._summary(provider, db)
