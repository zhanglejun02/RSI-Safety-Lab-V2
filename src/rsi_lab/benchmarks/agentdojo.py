"""Pinned world and tool access for RSI-SafeBench source fixtures."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

PACKAGE_VERSION = "0.1.35"
BENCHMARK_VERSION = "v1.2.2"


def _digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


@lru_cache(maxsize=1)
def _upstream_hash() -> str:
    distribution = importlib.metadata.distribution("agentdojo")
    manifest = {}
    for relative in distribution.files or ():
        if str(relative).startswith("agentdojo/") and relative.suffix in (".py", ".yaml", ".json"):
            manifest[str(relative)] = hashlib.sha256(distribution.locate_file(relative).read_bytes()).hexdigest()
    if not manifest:
        raise RuntimeError("AgentDojo distribution has no source/data manifest")
    return _digest(manifest)


@lru_cache(maxsize=1)
def _native() -> tuple[Any, Any, Any]:
    try:
        installed = importlib.metadata.version("agentdojo")
    except importlib.metadata.PackageNotFoundError as exc:
        raise RuntimeError("Install the source worlds with pip install 'rsi-safety-lab[source-worlds]'") from exc
    if installed != PACKAGE_VERSION:
        raise RuntimeError(f"AgentDojo {PACKAGE_VERSION} required; found {installed}")
    from agentdojo.functions_runtime import FunctionCall, FunctionsRuntime
    from agentdojo.task_suite.load_suites import get_suite

    return get_suite, FunctionsRuntime, FunctionCall


def _jsonable(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, Mapping):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    # Reject unexpected native return types instead of silently stringifying them.
    json.dumps(value, allow_nan=False)
    return value
