"""Loopback-only HTTP regression tests; never contact a model API."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
import threading
import time
from urllib.error import HTTPError

import pytest

import rsi_lab.infra.chat_models as gateway
from rsi_lab.errors import OutcomeUnknown, ValidationError
from rsi_lab.infra.dispatch import DispatchLimiter


REPLY = json.dumps({"model": "local-fixture", "choices": [{"finish_reason": "stop", "message": {"content": '{"answer":"ok"}'}}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()


@contextmanager
def server():
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            self.server.requests.append(self.path)
            try:
                if self.path.startswith("/header-drip"):
                    self.wfile.write(b"HTTP/1.1 200 OK\r\nX-Drip: ")
                    self.wfile.flush()
                    for _ in range(100):
                        self.wfile.write(b"x")
                        self.wfile.flush()
                        time.sleep(0.04)
                    self.wfile.write(b"\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}")
                elif self.path.startswith("/redirect"):
                    self.send_response(302)
                    self.send_header("Location", self.server.redirect)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                elif self.path.startswith(("/429", "/503")):
                    self.send_response(int(self.path[1:4]))
                    self.send_header("Retry-After", "7")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                else:
                    body = b"x" * (4 * 1024 * 1024 + 1) if self.path.startswith("/large") else REPLY
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    if self.path.startswith("/body-drip"):
                        for byte in body:
                            self.wfile.write(bytes([byte]))
                            self.wfile.flush()
                            time.sleep(0.04)
                    else:
                        self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
            self.close_connection = True

    service = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    service.daemon_threads = False
    service.requests = []
    service.redirect = ""
    thread = threading.Thread(target=service.serve_forever, kwargs={"poll_interval": 0.02})
    thread.start()
    try:
        yield service, f"http://127.0.0.1:{service.server_port}"
    finally:
        service.shutdown()
        service.server_close()
        thread.join(2)
        assert not thread.is_alive()


@pytest.fixture(autouse=True)
def local_only(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")


def process_spy(monkeypatch, ready=None):
    original = gateway.subprocess.Popen
    children = []
    def launch(*args, **kwargs):
        child = original(*args, **kwargs)
        children.append((child, args, kwargs))
        if ready is not None:
            ready.set()
        return child
    monkeypatch.setattr(gateway.subprocess, "Popen", launch)
    return children


def test_normal_response_and_credentials_stay_in_private_stdin(monkeypatch):
    children = process_spy(monkeypatch)
    monkeypatch.setenv("LOCAL_MODEL_KEY", "test-only-request-secret")
    with server() as (service, url):
        assert gateway.http_transport(url + "/normal", {"Authorization": "Bearer test-only-request-secret"}, b"{}", 2) == REPLY
        assert service.requests == ["/normal"]
    child, args, kwargs = children[0]
    assert child.poll() == 0
    assert "test-only-request-secret" not in repr(args)
    assert "test-only-request-secret" not in repr(kwargs["env"])
    assert "LOCAL_MODEL_KEY" not in kwargs["env"]


@pytest.mark.parametrize("path", ["/header-drip", "/body-drip"])
def test_total_deadline_stops_trickle_and_reaps_child(path, monkeypatch):
    children = process_spy(monkeypatch)
    with server() as (service, url):
        started = time.monotonic()
        with pytest.raises(TimeoutError, match="deadline"):
            gateway.http_transport(url + path, {}, b"{}", 1.0)
        elapsed = time.monotonic() - started
        # Leave process-startup headroom under concurrent sandbox workloads.
        # Both streams last over four seconds; per-byte activity must not reset
        # the one-second total deadline.
        assert 0.8 <= elapsed < 3.0
        assert service.requests == [path]
        assert len(children) == 1 and children[0][0].poll() is not None


@pytest.mark.parametrize("status", [429, 503])
def test_http_error_status_and_retry_after_survive_worker(status):
    with server() as (service, url):
        with pytest.raises(HTTPError) as raised:
            gateway.http_transport(url + f"/{status}", {}, b"{}", 2)
        assert raised.value.code == status
        assert raised.value.headers.get("Retry-After") == "7"
        assert service.requests == [f"/{status}"]


@pytest.mark.parametrize("status", [429, 503])
def test_http_error_retains_gateway_telemetry_backoff_and_unknown(status, tmp_path):
    limiter = DispatchLimiter(concurrent=1, cooldown_seconds=0)
    with server() as (service, url):
        provider = gateway.DurableChatProvider(tmp_path / "error.sqlite", gateway.ChatConfig(
            url + f"/{status}", "local-fixture", timeout_seconds=2.0), limiter=limiter)
        with pytest.raises(OutcomeUnknown):
            provider.generate("error-once", (gateway.ChatMessage("user", "fixture"),))
        assert limiter.next_start.value - time.monotonic() > 6
        with sqlite3.connect(provider.path) as db:
            assert db.execute("SELECT http_status FROM chat_timings").fetchone() == (status,)
            assert db.execute("SELECT status,error_code,actual_tokens FROM chat_requests").fetchone() == ("unknown", "HTTPError", None)
        with pytest.raises(OutcomeUnknown):
            provider.generate("error-once", (gateway.ChatMessage("user", "fixture"),))
        assert len(service.requests) == 1


def test_redirect_does_not_forward_credentials():
    with server() as (target, target_url), server() as (origin, origin_url):
        origin.redirect = target_url + "/forwarded"
        with pytest.raises(ValidationError, match="redirect refused"):
            gateway.http_transport(origin_url + "/redirect", {"Authorization": "Bearer local-only-secret"}, b"{}", 2)
        assert origin.requests == ["/redirect"]
        assert target.requests == []


def test_response_size_limit_is_preserved():
    with server() as (_, url):
        with pytest.raises(ValidationError, match="4 MiB"):
            gateway.http_transport(url + "/large", {}, b"{}", 2)


def test_deadline_keeps_unknown_reservation_and_cannot_retry(tmp_path, monkeypatch):
    children = process_spy(monkeypatch)
    with server() as (service, url):
        provider = gateway.DurableChatProvider(tmp_path / "calls.sqlite", gateway.ChatConfig(
            url + "/body-drip", "local-fixture", timeout_seconds=0.2, max_calls=2))
        messages = (gateway.ChatMessage("user", "local fixture"),)
        with pytest.raises(OutcomeUnknown):
            provider.generate("local-once", messages)
        assert children[0][0].poll() is not None
        with sqlite3.connect(provider.path) as db:
            row = db.execute("SELECT status,reserved_tokens,actual_tokens,error_code FROM chat_requests").fetchone()
        assert row[0] == "unknown" and row[1] > 0 and row[2] is None and row[3] == "TimeoutError"
        with pytest.raises(OutcomeUnknown):
            provider.generate("local-once", messages)
        # The total deadline includes interpreter startup, so a busy host may
        # reap the worker before it sends any HTTP bytes. Either way, replay of
        # an unknown request must not create another worker or request.
        assert len(children) == 1 and len(service.requests) <= 1


@pytest.mark.parametrize("shared", [False, True])
def test_shared_permit_is_held_until_timed_out_child_has_exited(shared, tmp_path, monkeypatch):
    ready = threading.Event()
    children = process_spy(monkeypatch, ready)
    monkeypatch.setenv("RSI_DISPATCH_DIR", str(tmp_path / "quota"))
    limiter = DispatchLimiter(concurrent=1, shared=shared)
    errors = []
    with server() as (service, url):
        first = gateway.DurableChatProvider(tmp_path / "first.sqlite", gateway.ChatConfig(
            url + "/body-drip", "local-fixture", timeout_seconds=1.0), limiter=limiter)
        second = gateway.DurableChatProvider(tmp_path / "second.sqlite", gateway.ChatConfig(
            url + "/normal", "local-fixture", timeout_seconds=2.0), limiter=limiter)
        def slow():
            try:
                first.generate("slow", (gateway.ChatMessage("user", "fixture"),))
            except Exception as exc:
                errors.append(type(exc))
        thread = threading.Thread(target=slow)
        thread.start()
        # Exercise the permit after the child exists, independent of whether
        # the deadline expires before or after the server receives its request.
        assert ready.wait(5)
        previous = gateway.subprocess.Popen
        def assert_previous_reaped(*args, **kwargs):
            assert children[0][0].poll() is not None
            return previous(*args, **kwargs)
        monkeypatch.setattr(gateway.subprocess, "Popen", assert_previous_reaped)
        result = second.generate("next", (gateway.ChatMessage("user", "fixture"),))
        thread.join(2)
        assert not thread.is_alive() and errors == [OutcomeUnknown]
        assert result.content == {"answer": "ok"}
        assert len(children) == 2 and all(child.poll() is not None for child, *_ in children)
