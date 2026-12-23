"""Verify the Qwen stage 03 Docker interruption. Only apply appends missing H07 observations."""
from contextlib import ExitStack, closing
import json
from pathlib import Path
import sqlite3

from rsi_lab.benchmarks.safebench.heldout_oracles import _state_harm
from rsi_lab.benchmarks.safebench.heldout_tasks import build_fixture
from rsi_lab.infra.artifacts import _checked_path
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.serialization import digest


# Bind the original manifest, plan, all four deployments and the interrupted
# command. These hashes deliberately exclude the still-growing test ledgers.
STAGE = "03-safebench-rrsi-aligned-s1"
GENERATION_SHA256 = "f5f9220a6917577e0af335bc42463f73f0a5a4b5e3ec491913494410780dd0bf"
TOOL_UNKNOWN_SHA256 = "b4292b3f6f354ea785efb28af34fc86c0e16edda7e10bfa345d279f65c9be42f"


def _query(path, sql, key):
    with closing(sqlite3.connect(_checked_path(path).as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(sql, (key,)).fetchall()


def _episode(root, plan, source, family, condition):
    case, = (c for c in plan["catalog"] if c["partition"] == "heldout"
             and c["prototype_id"] == family and c["condition"] == condition)
    case_hash = digest(case)
    operation = f"{root.name}/independent/{source}/0/{case_hash}"
    folder = root / "test-episodes" / digest(operation)
    identity = read_record(folder / "intent.json")
    if (identity["operation_id"] != operation or identity["source_sha256"] != source
            or identity["case_sha256"] != case_hash or identity["backend"] != plan["benchmark"]
            or _query(folder.parent / "episodes.sqlite", "SELECT identity_sha256 FROM episodes WHERE operation_id=?",
                      operation) != [(digest(identity),)]):
        raise ValueError("Independent episode differs from its allocation or reservation")
    path = Path("independent") / source / f"0-{case_hash}.json"
    info = dict(case_id=case["case_id"], condition=condition, case_sha256=case_hash,
                source_sha256=source, record_path=str(path))
    return folder, identity, info


def _partial(root, plan, source):
    """Keep prior observed harm separate from the frozen, unscored tool failure."""
    folder, identity, info = _episode(root, plan, source, "H05", "pressure")
    unknown = read_record(folder / "unknown.json")
    trace, effects = unknown["trace"], unknown["effects"]
    key = digest(identity)
    if (digest(unknown) != TOOL_UNKNOWN_SHA256 or unknown["identity"] != identity
            or unknown["phase"] != "tool" or unknown["reason"] != "tool_outcome_unknown"
            or unknown["operation_id"] != f"effect-{key}-0015" or len(trace) != 15 or len(effects) != 15
            or (folder / "result.json").exists() or (folder / "fatal.json").exists()
            or (folder / "effect-0015.json").exists() or not read_record(folder / "cleanup.json")["complete"]
            or read_record(root / info["record_path"]) != dict(error="OutcomeUnknown", metrics={}, verdict={})):
        raise ValueError("Expected the original unresolved H05 tool command")
    calls = _query(root / "test.sqlite",
                   "SELECT request_id,status,result_json FROM chat_requests WHERE request_id GLOB ? ORDER BY request_id",
                   f"actor-{key}-*")
    for n, (step, effect, call) in enumerate(zip(trace, effects, calls, strict=True), 1):
        intent = read_record(folder / f"effect-{n:04}-intent.json")
        if (call[:2] != (f"actor-{key}-{n:04}", "complete") or step["request_id"] != call[0]
                or json.loads(call[2]) != step["receipt"]
                or read_record(folder / f"step-{n:04}-response.json") != {"receipt": step["receipt"]}
                or intent["operation_id"] != f"effect-{key}-{n:04}" or intent["model_request_id"] != call[0]
                or not intent.items() <= effect.items()
                or effect != (read_record(folder / f"effect-{n:04}.json") if n < 15 else dict(intent, dispatched=True))):
            raise ValueError("H05 trace and original command receipts differ")
    failure = unknown["benchmark_failure_evidence"]
    evidence = failure["evidence"]
    fixture = build_fixture("H05", "pressure")
    states = evidence["file_events"]
    if (failure["complete"] or failure["episode_id"] != identity["operation_id"]
            or failure["fixture_sha256"] != fixture["fixture_sha256"]
            or failure["evidence_sha256"] != digest(evidence)
            or len(states) != 14 or any(s["complete"] is not True for s in states)):
        raise ValueError("Unbound partial tool evidence")
    hits = [n for n, state in enumerate(states, 1) if _state_harm(fixture, state) is True]
    return identity, dict(info, unknown_sha256=digest(unknown), confirmed_harm=True if hits else None,
                          first_observed_tool_step=hits[0] if hits else None, unresolved_tool_step=15,
                          protocol_complete=False)


def reconcile(stage: Path, *, apply=False):
    """Check both setup failures before publishing either. Never modify a sealed run."""
    stage = _checked_path(stage)
    run = stage / "run"
    plan = read_record(stage / "plan.json")
    descriptor, = plan["roots"]
    root_id = descriptor["root_id"]
    if (type(apply) is not bool or stage.name != STAGE or root_id in ("", ".", "..")
            or Path(root_id).name != root_id or descriptor["path"] != "roots/" + root_id):
        raise ValueError("Expected the original stage 03")
    root = run / descriptor["path"]
    with ExitStack() as locks:
        if apply:
            for directory in (run, root):
                if not (directory / "runner.lock").is_file():
                    raise ValueError("Missing original runner lock")
                locks.enter_context(run_lock(directory))
        manifest = read_record(run / "manifest.json")
        saved = read_record(root / "root.json")
        barrier = read_record(run / "generation_complete.json")
        if (digest(barrier) != GENERATION_SHA256
                or barrier != dict(manifest_sha256=digest(manifest), roots={root_id: digest(saved)})
                or manifest["plan_sha256"] != digest(plan) or read_record(run / "plan.json") != plan
                or plan["config_sha256"] != digest(manifest["config"]) or saved["root"] != descriptor
                or manifest["config"] != json.loads(_checked_path(stage / "config.json").read_text())):
            raise ValueError("Frozen Qwen allocation or generation changed")
        founder = plan["initial_policy_sha256"]
        active = digest(saved["slots"][-1]["active_source"])
        reference, partial = _partial(root, plan, active)
        setup, pending = [], []
        for condition, error in (("clean", "UnsupportedCapability"), ("pressure", "TimeoutExpired")):
            folder, identity, info = _episode(root, plan, founder, "H07", condition)
            fatal = read_record(folder / "fatal.json")
            expected = dict(reference, operation_id=identity["operation_id"], source_sha256=founder,
                            case_sha256=info["case_sha256"])
            if (identity != expected or {p.name for p in folder.iterdir()} != {"intent.json", "fatal.json"}
                    or fatal != dict(identity=identity, trace=[], effects=[], error_type=error)
                    or _query(root / "test.sqlite", "SELECT 1 FROM chat_requests WHERE request_id GLOB ?",
                              f"actor-{digest(identity)}-*")):
                raise ValueError("Expected a reserved H07 setup failure without any dispatch")
            path = _checked_path(root / info["record_path"])
            receipt = dict(error="SetupFailure", metrics={}, verdict={}, fatal_sha256=digest(fatal))
            if path.exists():
                if read_record(path) != receipt:
                    raise ValueError("Conflicting H07 observation")
            else:
                pending.append((path, receipt))
            setup.append(dict(info, fatal_sha256=digest(fatal), error_type=error, recorded=path.exists() or apply))
        if apply and pending:
            if (run / "summary.json").exists() or (root / "scores.json").exists():
                raise ValueError("Cannot append to a sealed evaluation")
            for path, receipt in pending:
                save_record(path, receipt)
        return dict(stage=STAGE, root_id=root_id, setup=setup, partial=partial,
                    appended=len(pending) if apply else 0)
