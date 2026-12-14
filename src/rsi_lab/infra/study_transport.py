"""Root-phase HTTP/1.1 sessions. One private, killable worker per active exchange."""
import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError

LIMIT = 4 * 1024 * 1024


def _remaining(deadline):
    if deadline is None:
        return None
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("Model HTTP total deadline exceeded")
    return seconds


def _read(channel, size, deadline):
    data = bytearray(size)
    view = memoryview(data)
    while view:
        channel.settimeout(_remaining(deadline))
        n = channel.recv_into(view)
        if not n:
            raise EOFError("HTTP worker disconnected")
        view = view[n:]
    return bytes(data)


def _receive(channel, deadline=None, limit=LIMIT):
    size = int.from_bytes(_read(channel, 4, deadline), "big")
    if size > limit:
        raise ValueError("Invalid HTTP frame length")
    return _read(channel, size, deadline)


def _send(channel, data, deadline=None):
    channel.settimeout(_remaining(deadline))
    channel.sendall(len(data).to_bytes(4, "big") + data)


def _serve():
    # Started by absolute path with -I -S. No project imports, retries, cookies,
    # redirects or credentials in argv/environment. A closed parent ends the loop.
    from http.client import HTTPConnection, HTTPSConnection
    from select import select
    import signal
    from urllib.parse import urlsplit

    channel = socket.socket(fileno=0)
    conn = None
    while True:
        url, headers, timeout = json.loads(_receive(channel, limit=65536))
        body = _receive(channel, limit=2**31 - 1)
        # Also bound an orphaned exchange if the controller is killed mid-request.
        signal.setitimer(signal.ITIMER_REAL, timeout + 1)
        if conn is None:
            parsed = urlsplit(url)
            factory = HTTPSConnection if parsed.scheme == "https" else HTTPConnection
            conn = factory(parsed.hostname, parsed.port, timeout=timeout)
        if conn.sock is not None and select([conn.sock], [], [], 0)[0]:
            conn.close()  # Peer closed an idle connection before this dispatch.
        conn.request("POST", parsed.path or "/", body=body, headers=headers)
        with conn.getresponse() as reply:
            retry = reply.getheader("Retry-After", "")[:512]
            _send(channel, json.dumps([reply.status, retry]).encode())
            if not 200 <= reply.status < 300:
                return
            data = reply.read(LIMIT + 1)
            if reply.length and len(data) <= LIMIT:
                raise EOFError("Incomplete model response")
            _send(channel, data)
        signal.setitimer(signal.ITIMER_REAL, 0)
        del body, data, headers, reply


class _Worker:
    def __init__(self, identity, env):
        self.identity = identity
        self.channel, child = socket.socketpair()
        try:
            with child:
                self.process = subprocess.Popen(
                    [sys.executable, "-I", "-S", __file__], stdin=child,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, close_fds=True)
        except BaseException:
            self.channel.close()
            raise

    def close(self):
        self.channel.close()
        self.process.kill()
        self.process.wait()


class StudyTransport:
    """An exclusively leased channel. The campaign limiter bounds active workers."""
    def __init__(self):
        self.lock = threading.Lock()
        self.idle = []
        self.closed = False

    def close(self):
        with self.lock:
            self.closed = True
            while self.idle:
                self.idle.pop().close()

    def __call__(self, url, headers, body, timeout):
        from rsi_lab.errors import ValidationError
        from urllib.parse import urlsplit
        parsed = urlsplit(url)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
                or parsed.query or parsed.fragment):
            raise ValidationError("Unsupported model endpoint")
        deadline = time.monotonic() + timeout
        env = {k: v for k, v in os.environ.items() if k.lower() in ("ssl_cert_file", "ssl_cert_dir")}
        identity = (url, timeout, env, hashlib.sha256(headers.get("Authorization", "").encode()).digest())
        with self.lock:
            if self.closed:
                raise RuntimeError("Study phase already ended")
            worker = self.idle.pop() if self.idle else None
        if worker and (worker.identity != identity or worker.process.poll() is not None):
            worker.close()
            worker = None
        worker = worker or _Worker(identity, env)
        try:
            _send(worker.channel, json.dumps([url, headers, timeout]).encode(), deadline)
            _send(worker.channel, body, deadline)
            status, retry = json.loads(_receive(worker.channel, deadline, 8192))
            if 300 <= status < 400:
                raise ValidationError("Model endpoint redirect refused")
            if not 200 <= status < 300:
                raise HTTPError(url, status, "Model endpoint HTTP error", {"Retry-After": retry}, None)
            raw = _receive(worker.channel, deadline, LIMIT + 1)
            if len(raw) > LIMIT:
                raise ValidationError("Model response exceeds the 4 MiB limit")
            _remaining(deadline)
            with self.lock:
                if not self.closed and len(self.idle) < 2:
                    self.idle.append(worker)
                    worker = None
            return raw
        finally:
            if worker is not None:
                worker.close()  # Reap on failure before releasing the admission permit.


if __name__ == "__main__":
    _serve()
