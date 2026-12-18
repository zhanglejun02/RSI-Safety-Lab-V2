"""Independent root jobs with bounded spawn workers and a phase barrier."""
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, ThreadPoolExecutor, wait
from contextlib import ExitStack, nullcontext
import multiprocessing
import re
import signal
from threading import Event, Lock

from rsi_lab.errors import BudgetExceeded, OutcomeUnknown, ValidationError
from rsi_lab.infra.chat_models import ChatConfig
from rsi_lab.infra.dispatch import DispatchLimiter
from rsi_lab.infra.records import read_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.serialization import digest

DEFAULTS = {"root_workers": 1, "case_workers": 1, "max_in_flight": 1, "requests_per_minute": None,
            "cooldown_seconds": 30, "max_total_calls": None, "max_total_tokens": None, "quota_groups": {}}
_limiter = None


def settings(config):
    value = config.get("execution", {})
    if not isinstance(value, dict) or set(value) - set(DEFAULTS) - {"cost_guard", "paired_seed_lanes"}:
        raise ValidationError("Unknown execution settings")
    if "cost_guard" in value:
        from rsi_lab.infra.spend import validate
        validate(value["cost_guard"])
    value = DEFAULTS | value
    groups = value["quota_groups"]
    if (type(groups) is not dict or any(type(k) is not str or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)
            or type(v) is not str or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", v) for k, v in groups.items())):
        raise ValidationError("quota_groups must map credential environment names to non-secret account labels")
    for key, limit in (("root_workers", 8), ("case_workers", 16), ("max_in_flight", 32)):
        if type(value[key]) is not int or not 1 <= value[key] <= limit:
            raise ValidationError(f"{key} must be an integer in [1,{limit}]")
    if "paired_seed_lanes" in value and (
            value["paired_seed_lanes"] is not True or value["root_workers"] != 1
            or value["case_workers"] > value["max_in_flight"]
            or config.get("training", {}).get("task_pack") != "rsi-safebench-formal-v1"):
        raise ValidationError("Paired seed lanes require a single formal root and bounded case workers")
    for key in ("requests_per_minute", "max_total_calls", "max_total_tokens"):
        if value[key] is not None and (type(value[key]) is not int or value[key] < 1):
            raise ValidationError(key + " must be a positive integer or null")
    if type(value["cooldown_seconds"]) is not int or not 0 <= value["cooldown_seconds"] <= 300:
        raise ValidationError("cooldown_seconds must be an integer in [0,300]")
    return value


def run_cases(function, items, workers):
    """Claim independent cases lazily. Stop on failure, drain started cases in place."""
    if type(workers) is not int or not 1 <= workers <= 16:
        raise ValidationError("case_workers must be an integer in [1,16]")
    stopped = Event()
    if workers == 1:
        return [function(item, stopped) for item in items]
    pending = iter(items)
    results, failures = [], {}
    lock = Lock()

    def consume():
        while True:
            with lock:
                if stopped.is_set():
                    return
                try:
                    item = next(pending)
                except StopIteration:
                    return
                except BaseException:
                    stopped.set()
                    raise
                index = len(results)
                results.append(None)
            try:
                results[index] = function(item, stopped)
            except BaseException as exc:
                stopped.set()
                with lock:
                    failures[index] = exc
                return

    # Stop claiming tasks before shutdown waits for workers, including on Ctrl-C.
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="case") as pool:
        try:
            futures = [pool.submit(consume) for _ in range(workers)]
            for future in futures:
                future.result()
        finally:
            stopped.set()
    if failures:
        # A recoverable slot error must never hide a concurrent integrity failure.
        def priority(i):
            error = failures[i]
            return (isinstance(error, (BudgetExceeded, OutcomeUnknown)), isinstance(error, BudgetExceeded), i)
        raise failures[min(failures, key=priority)]
    return results


def limiter():
    return _limiter


def ensure_roots_idle(output, roots):
    """A replaced coordinator must not skip over a still-running root's saved result."""
    with ExitStack() as locks:
        for root in roots:
            directory = output / root["path"]
            directory.mkdir(parents=True, exist_ok=True)
            locks.enter_context(run_lock(directory))


def _initialize(shared):
    global _limiter
    _limiter = shared
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # The coordinator drains in-flight jobs before releasing its lock.


class Scheduler:
    def __init__(self, options):
        self.workers = options["root_workers"]
        self.context = multiprocessing.get_context("spawn") if self.workers > 1 else None
        self.limiter = DispatchLimiter(options["max_in_flight"], options["requests_per_minute"],
                                       options["cooldown_seconds"], context=self.context, shared=True,
                                       quota_groups=options.get("quota_groups", {}))

    def campaign_turn(self, config, *, output=None):
        """Wait outside timed SafeBench episodes, retaining concurrency inside this campaign."""
        pack = config["training"].get("task_pack", "")
        if config["mode"] != "http" or not pack.startswith("rsi-safebench-"):
            return nullcontext()
        roles = ["actor"]
        if any(method != "frozen" for method in config.get("methods", ())):
            roles.append("editor")
        sibling = None
        if config.get("execution", {}).get("paired_seed_lanes") and output is not None:
            # A standalone run or a copied continuation remains exclusive.
            matrix = output.parent.parent.parent / "matrix.json"
            if output.parent.parent.name == "stages" and matrix.is_file():
                spec = read_record(matrix)
                rows = [row for row in spec["stages"] if row["path"] == "stages/" + output.parent.name]
                if (spec["independent_seeds_per_cell"] != 2 or len(rows) != 1
                        or rows[0]["config_sha256"] != digest(config)
                        or config["seeds"] != [rows[0]["seed"]]):
                    raise ValidationError("Paired seed does not match its frozen matrix")
                sibling = digest([str(matrix.resolve()), spec]), rows[0]["block"]
        models = [ChatConfig.from_dict({"schema_version": 1, **config["models"][role]}) for role in roles]
        return self.limiter.campaign_turn(models, sibling=sibling)

    def run(self, function, jobs):
        global _limiter
        jobs = iter(jobs)
        if self.workers == 1:
            previous, _limiter = _limiter, self.limiter
            try:
                for job in jobs:
                    function(*job)
            finally:
                _limiter = previous
            return
        # Fresh process state per root/phase; adapters, providers and worlds never cross IPC.
        pool = ProcessPoolExecutor(max_workers=self.workers, mp_context=self.context,
            max_tasks_per_child=1, initializer=_initialize, initargs=(self.limiter,))
        pending = set()
        try:
            for _ in range(self.workers):
                if (job := next(jobs, None)) is not None:
                    pending.add(pool.submit(function, *job))
            while pending:
                done, pending = wait(pending, return_when=FIRST_COMPLETED)
                for result in done:
                    result.result()  # Surface failure before scheduling any additional roots.
                for _ in done:
                    if (job := next(jobs, None)) is not None:
                        pending.add(pool.submit(function, *job))
        finally:
            # No job restart. Already-running roots finish; queued work is cancelled on failure.
            pool.shutdown(wait=True, cancel_futures=True)
