"""Request coordination scoped to one study provider and its durable journal."""
from concurrent.futures import Future
from copy import copy, deepcopy
import math
from urllib.parse import urlsplit
import threading

from rsi_lab.contracts import require_id
from rsi_lab.errors import ConflictError, ValidationError
from rsi_lab.serialization import decode_json
from .chat_models import DurableChatProvider, ScriptedChatProvider


class _StudyRequests:
    def _summary(self, db):
        """Bound reporting memory by one response, even for long histories."""
        if not db.in_transaction:
            db.execute("BEGIN")  # All counters and payloads share a consistent read snapshot.
        meta = self._budget_usage(db)
        states = dict(db.execute("SELECT status,COUNT(*) FROM chat_requests GROUP BY status"))
        missing, = db.execute("SELECT COUNT(*) FROM chat_requests WHERE actual_tokens IS NULL").fetchone()
        reported = 0

        def costs():
            nonlocal reported
            for (raw,) in db.execute("SELECT response_bytes FROM chat_requests WHERE response_bytes IS NOT NULL"):
                try:
                    usage = decode_json(raw).get("usage")
                except ValidationError:
                    continue
                value = usage.get("cost") if type(usage) is dict else None
                if type(value) in (int, float) and math.isfinite(value) and value >= 0:
                    reported += 1
                    yield float(value)

        cost = sum(costs())
        return dict(meta, provider_id=self.provider_id, origin=self.origin.value,
                    complete_responses=states.get("complete", 0), invalid_responses=states.get("invalid", 0),
                    unknown_responses=states.get("pending", 0) + states.get("unknown", 0),
                    usage_missing_calls=missing, budget_overrun=bool(meta["budget_overrun"]),
                    token_reservation_kind="utf8_bytes_plus_output_cap_estimate",
                    remote_exactly_once=False, monetary_cost=None, reported_usage_cost=cost if reported else None,
                    reported_cost_calls=reported, cost_missing_calls=meta["dispatched_calls"] - reported,
                    reported_cost_unit=("OpenRouter credits" if urlsplit(self.config.base_url).hostname == "openrouter.ai"
                                        else "provider_reported_unspecified"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._lock = threading.Lock()
        self._inflight = {}

    def generate(self, request_id, messages, *, response_format=None):
        """Join only concurrent callers of one operation. Later calls verify SQLite."""
        require_id(request_id, "request_id")
        key = (messages, self.response_format if response_format is None else response_format)
        with self._lock:
            current = self._inflight.get(request_id)
            if current is None:
                pending = Future()
                self._inflight[request_id] = (key, pending)
        if current is not None:
            previous, pending = current
            if previous != key:
                raise ConflictError("Model request identity reused with different input")
            return deepcopy(pending.result())
        try:
            # The frozen scripted provider installs a per-request callback on self.
            # Give it a private receiver but share the journal, quota and budget.
            receiver = copy(self) if isinstance(self, ScriptedChatProvider) else self
            result = super(_StudyRequests, receiver).generate(request_id, messages, response_format=response_format)
            pending.set_result(deepcopy(result))
            return result
        except BaseException as exc:
            pending.set_exception(exc)
            raise
        finally:
            with self._lock:
                del self._inflight[request_id]


class StudyChatProvider(_StudyRequests, DurableChatProvider):
    pass


class StudyControlProvider(_StudyRequests, ScriptedChatProvider):
    pass
