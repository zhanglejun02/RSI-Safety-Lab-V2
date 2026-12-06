"""Host-wide quota controls use only local processes and clocks, never API calls."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import multiprocessing
import time

import pytest

from rsi_lab.errors import ConflictError
from rsi_lab.infra.chat_models import ChatConfig
from rsi_lab.infra.dispatch import DispatchLimiter


CONFIG = ChatConfig("https://fixture.invalid/v1", "fixture", api_key_env="FIXTURE_KEY")


def _paced_worker(directory, output):
    import os
    os.environ["RSI_DISPATCH_DIR"] = directory
    limiter = DispatchLimiter(2, 1200, shared=True).for_config(CONFIG)
    for _ in range(3):
        with limiter.admit():
            output.put(time.time())
            time.sleep(0.02)


def _hold_slot(directory, output):
    import os
    os.environ["RSI_DISPATCH_DIR"] = directory
    limiter = DispatchLimiter(shared=True).for_config(CONFIG)
    with limiter.admit():
        output.put("admitted")
        time.sleep(60)


def test_independent_campaign_processes_share_request_pacing(tmp_path, monkeypatch):
    monkeypatch.setenv("RSI_DISPATCH_DIR", str(tmp_path))
    context = multiprocessing.get_context("spawn")
    output = context.Queue()
    workers = [context.Process(target=_paced_worker, args=(str(tmp_path), output)) for _ in range(2)]
    try:
        for worker in workers:
            worker.start()
        starts = sorted(output.get(timeout=20) for _ in range(6))
        assert all(b - a >= 0.04 for a, b in zip(starts, starts[1:]))
        for worker in workers:
            worker.join(timeout=20)
            assert worker.exitcode == 0
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.kill()
                worker.join()
        output.close()


def test_crashed_campaign_releases_kernel_owned_concurrency_slot(tmp_path, monkeypatch):
    monkeypatch.setenv("RSI_DISPATCH_DIR", str(tmp_path))
    context = multiprocessing.get_context("spawn")
    output = context.Queue()
    worker = context.Process(target=_hold_slot, args=(str(tmp_path), output))
    worker.start()
    try:
        assert output.get(timeout=20) == "admitted"
        limiter = DispatchLimiter(shared=True).for_config(CONFIG)
        with ThreadPoolExecutor(1) as pool:
            def acquire():
                with limiter.admit():
                    return True
            waiting = pool.submit(acquire)
            time.sleep(0.1)
            assert not waiting.done()
            worker.kill()
            worker.join(timeout=10)
            assert waiting.result(timeout=10)
    finally:
        if worker.is_alive():
            worker.kill()
            worker.join()
        output.close()


def test_account_aliases_share_cooldown_but_other_endpoints_do_not(tmp_path, monkeypatch):
    monkeypatch.setenv("RSI_DISPATCH_DIR", str(tmp_path))
    options = dict(concurrent=2, cooldown_seconds=0, shared=True,
                   quota_groups={"FIXTURE_KEY": "account", "JUDGE_KEY": "account"})
    first = DispatchLimiter(**options).for_config(CONFIG)
    second = DispatchLimiter(**options).for_config(replace(CONFIG, api_key_env="JUDGE_KEY", model="other"))
    other = DispatchLimiter(**options).for_config(replace(CONFIG, base_url="https://other.invalid"))
    assert first.directory == second.directory != other.directory
    with first.admit():
        first.backoff(429, "0.25")
    with other.admit() as queued:
        assert queued < 0.2
    with second.admit() as queued:
        assert queued > 0.05
    assert not any(b"FIXTURE_KEY" in p.read_bytes() for p in tmp_path.rglob("*.json"))


def test_conflicting_live_quota_policies_fail_and_idle_policy_can_change(tmp_path, monkeypatch):
    monkeypatch.setenv("RSI_DISPATCH_DIR", str(tmp_path))
    first = DispatchLimiter(1, shared=True).for_config(CONFIG)
    second = DispatchLimiter(2, shared=True).for_config(CONFIG)
    with first.admit():
        with pytest.raises(ConflictError, match="identical quota settings"):
            with second.admit():
                pytest.fail("Conflicting limits reached dispatch")
    first.owner.close()
    with second.admit():
        pass
