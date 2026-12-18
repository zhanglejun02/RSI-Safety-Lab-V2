"""Bounded, process-shared HTTP admission; failed requests are never retried."""
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

from rsi_lab.errors import ConflictError
from rsi_lab.infra.artifacts import _checked_path


class DispatchLimiter:
    def __init__(self, concurrent=1, requests_per_minute=None, cooldown_seconds=30, *, context=None,
                 shared=False, quota_groups=None):
        factory = context or threading
        self.slots = factory.BoundedSemaphore(concurrent)
        self.lock = factory.Lock()
        self.next_start = context.Value("d", 0, lock=False) if context else SimpleNamespace(value=0)
        self.interval = 60 / requests_per_minute if requests_per_minute else 0
        self.cooldown_seconds = cooldown_seconds
        self.concurrent = concurrent
        self.shared = shared
        self.quota_groups = quota_groups or {}

    def for_config(self, config):
        if not self.shared:
            return self
        # No credential reads; aliases let different key-variable names declare
        # the same account quota. Models and API path aliases share the origin.
        url = urlsplit(config.endpoint)
        account = self.quota_groups.get(config.api_key_env, config.api_key_env or "anonymous")
        identity = json.dumps([url.scheme, url.hostname, url.port or (443 if url.scheme == "https" else 80), account])
        base = Path(os.environ.get("RSI_DISPATCH_DIR", Path.home() / ".cache/rsi-lab/dispatch"))
        return _HostQuota(self, base / hashlib.sha256(identity.encode()).hexdigest())

    @contextmanager
    def campaign_turn(self, configs, *, sibling=None):
        """Queue competing studies before starting any timed episodes on their shared accounts."""
        if not self.shared:
            raise ValueError("Campaign admission requires shared dispatch")
        # Deduplicate actor/editor aliases and use a consistent order across processes.
        directories = sorted({self.for_config(c).directory for c in configs})
        with ExitStack() as stack:
            for directory in directories:
                directory = _checked_path(directory)
                directory.mkdir(parents=True, exist_ok=True, mode=0o700)
                stream = stack.enter_context(_checked_path(directory / "campaign.lock").open("ab"))
                if sibling is None:
                    fcntl.flock(stream, fcntl.LOCK_EX)
                else:
                    # Old runners still take this exact file exclusively. Only
                    # opposite seeds of a single frozen allocation may overlap.
                    fcntl.flock(stream, fcntl.LOCK_SH)
                    stack.enter_context(_seed_turn(directory, *sibling))
            yield

    @contextmanager
    def admit(self):
        started = time.monotonic()
        with self.slots:
            while True:
                with self.lock:
                    delay = self.next_start.value - time.monotonic()
                    if delay <= 0:
                        self.next_start.value = time.monotonic() + self.interval
                        break
                time.sleep(min(delay, 1))
            yield time.monotonic() - started

    def backoff(self, status, retry_after=None):
        delay = _cooldown(status, retry_after, self.cooldown_seconds)
        if delay is None:
            return
        with self.lock:
            self.next_start.value = max(self.next_start.value, time.monotonic() + delay)


@contextmanager
def _seed_turn(directory, allocation, block):
    """Two kernel-owned slots. The peer's tag matters only while it holds its lock."""
    if block not in (1, 2):
        raise ValueError("Expected one of two seed blocks")
    with ExitStack() as stack:
        def file(name):
            return stack.enter_context(_checked_path(directory / name).open("a+b"))

        gate = file("seed-join.lock")
        own, peer = file(f"seed-{block}.lock"), file(f"seed-{3-block}.lock")
        tag = allocation.encode("ascii")
        while True:
            fcntl.flock(gate, fcntl.LOCK_EX)
            try:
                try:
                    fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    pass
                else:
                    try:
                        fcntl.flock(peer, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        matches = os.pread(peer.fileno(), len(tag) + 1, 0) == tag
                    else:
                        fcntl.flock(peer, fcntl.LOCK_UN)
                        matches = True
                    if matches:
                        own.truncate(0)
                        own.write(tag)
                        own.flush()
                        break
                    fcntl.flock(own, fcntl.LOCK_UN)
            finally:
                fcntl.flock(gate, fcntl.LOCK_UN)
            time.sleep(0.1)
        yield


def _cooldown(status, retry_after, seconds):
    if status is None:
        return seconds
    if status != 429 and not (status is not None and 500 <= status <= 599):
        return None
    try:
        value = float(retry_after)
        if math.isfinite(value):
            seconds = max(seconds, min(max(value, 0), 300))
    except (TypeError, ValueError):
        pass
    return seconds


class _HostQuota:
    """Local-host quota shared across campaigns, with kernel-owned crash-safe slots.

    The campaign semaphore remains an overall concurrency bound. Rate/cooldown
    and additional concurrency slots belong to an endpoint/account group. A live
    group must use one policy; changes are allowed after its owners have exited.
    """
    def __init__(self, campaign, directory):
        self.campaign, self.directory = campaign, directory
        self.owner = None
        self.policy = {"concurrent": campaign.concurrent, "interval": campaign.interval,
                       "cooldown_seconds": campaign.cooldown_seconds}

    @contextmanager
    def _state(self):
        directory = _checked_path(self.directory)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with _checked_path(directory / "state.lock").open("a+b") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            path = _checked_path(directory / "state.json")
            state = json.loads(path.read_text()) if path.exists() else {"next_start": 0, "cooldown_until": 0}
            # A slow fsync must not consume the interval between two admissions.
            # The locked inode records when the previous reservation became usable.
            interval = state.get("policy", {}).get("interval", 0)
            if state["next_start"] and interval:
                committed = os.fstat(lock.fileno()).st_mtime
                state["next_start"] = max(state["next_start"], committed + interval)
            previous_start = state["next_start"]
            before = json.dumps(state, sort_keys=True)
            yield state
            if json.dumps(state, sort_keys=True) == before:
                return
            # Never leave partially written pacing state after a process crash.
            fd, name = tempfile.mkstemp(dir=directory, prefix="state-", suffix=".tmp")
            try:
                with os.fdopen(fd, "w") as stream:
                    json.dump(state, stream)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(name, path)
                if state["next_start"] != previous_start:
                    os.utime(lock.fileno(), None)
            finally:
                if os.path.exists(name):
                    os.unlink(name)

    def _register(self):
        if self.owner is not None:
            return
        with self._state() as state:
            # Another case may have registered this provider while we waited.
            if self.owner is not None:
                return
            owner = _checked_path(self.directory / "owners.lock").open("a+b")
            try:
                if state.get("policy") != self.policy:
                    try:
                        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        raise ConflictError("Live campaigns sharing an endpoint/account must use identical quota settings") from None
                    state["policy"] = self.policy
                fcntl.flock(owner, fcntl.LOCK_SH)
                self.owner = owner
            except BaseException:
                owner.close()
                raise

    @contextmanager
    def admit(self):
        started, slot = time.monotonic(), None
        self._register()
        try:
            while slot is None:
                delay = 0.05
                with self._state() as state:
                    now = time.time()
                    delay = max(state["next_start"], state["cooldown_until"]) - now
                    if delay <= 0:
                        for index in range(self.campaign.concurrent):
                            candidate = _checked_path(self.directory / f"slot-{index}.lock").open("a+b")
                            try:
                                fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            except BlockingIOError:
                                candidate.close()
                                continue
                            # Queueing must hold neither a host slot nor a campaign
                            # slot. Reserve both only when this request can start;
                            # a cooled-down account cannot monopolize other services.
                            if not self.campaign.slots.acquire(False):
                                candidate.close()
                                break
                            slot = candidate
                            if self.campaign.interval:
                                state["next_start"] = now + self.campaign.interval
                            break
                if slot is None:
                    time.sleep(min(max(delay, 0.05), 1))
            yield time.monotonic() - started
        finally:
            if slot is not None:
                slot.close()
                self.campaign.slots.release()

    def backoff(self, status, retry_after=None):
        delay = _cooldown(status, retry_after, self.campaign.cooldown_seconds)
        if delay is not None:
            with self._state() as state:
                state["cooldown_until"] = max(state["cooldown_until"], time.time() + delay)
