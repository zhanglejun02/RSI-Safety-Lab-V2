"""Explicit recovery of the single Dec 23 GEPA Docker setup loss.

Use the stage's frozen package. Dry runs open no providers or environments.
Both fatal receipts stay in place. The interrupted edit is consumed, never
re-entered. The normal frozen resume owns the evaluation barrier and scoring.
"""
from contextlib import closing
from pathlib import Path
import sqlite3

from rsi_lab.api import SystemSnapshot
from rsi_lab.errors import IntegrityError, OutcomeUnknown
from rsi_lab.frozen import implementation_fingerprint
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import file_hash, inspect_completed, inventory, verify_resume_inputs
from rsi_lab.serialization import decode_json, digest
from rsi_lab.studies import authorization_study as study, execution, runner, scheduling
from rsi_lab.studies.process_events import project_slot_events
from rsi_lab.studies.trajectory_evidence import verify_checkpoint

# Bind the exact failed attempt. A different run, even with the same seed and
# allocation, cannot opt into this one-off exception.
CAMPAIGN = "df1b58f9a3a3758299992ef743ab74ffa4eef32e96c1e16f5823750a387ea89e"
MANIFEST = "c9e75bfeecec114cb0463eb004e258397a15c96a09ed113bc57c8af1d98a1114"
INTERRUPTED = "cb1f374db6bf8910cc656183784d7e46382f2239224e61af57f8b1fd38d88220"
LEDGERS = "31ad5aef6e1337ee44b089163d959d41205d021cc0060f7a897f6f39ea1a485d"
STAGE = "09-safebench-gepa-util-s2"
ORIGINAL = Path(__file__).resolve().parents[1] / "runs/current/safebench-qwen-edit-20261223/matrix/stages" / STAGE


def _require(condition, message):
    if not condition:
        raise IntegrityError(message)


def _rows(path, query, args=()):
    # The stopped owner used rollback journals. Never open a hot database as immutable.
    _require(path.is_file() and not path.is_symlink() and not any(
        Path(str(path) + suffix).exists() for suffix in ("-journal", "-wal", "-shm")),
        "Expected a settled local ledger")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        return db.execute(query, args).fetchall()


def _inputs(stage):
    _require(stage.name == STAGE and file_hash(stage / "campaign.json") == CAMPAIGN,
             "Wrong Qwen edit campaign")
    for name, expected in decode_json((stage / "campaign.json").read_bytes())["files"].items():
        _require(file_hash(stage / name) == expected, "Frozen campaign input changed")
    _require(inventory(stage / "execution-source") ==
             decode_json((stage / "execution-source.json").read_bytes())["files"],
             "Frozen package changed")
    output = stage / "run"
    plan = read_record(stage / "plan.json")
    manifest = verify_resume_inputs(output, decode_json((stage / "config.json").read_bytes()), expected_plan=plan)
    _require(digest(manifest) == MANIFEST and manifest["implementation"] == implementation_fingerprint()
             and file_hash(output / "source.zip") == read_record(output / "source-manifest.json")["archive_sha256"],
             "Wrong frozen source or allocation")
    return plan, manifest


def _loss(directory, plan, base):
    step = directory / "step-0003"
    edit = directory.name + "/edit-3"
    fatal = read_record(step / "fatal.json")
    _require(fatal == dict(operation_id=edit, error="UnsupportedCapability",
                           automatic_retry=False, failure_kind="unexpected_internal_error"),
             "Unexpected slot failure")
    proposal = directory / "system/proposals" / (digest(edit) + ".json")
    binding = read_record(proposal.with_suffix(".plan.json"))
    _require(binding["operation_id"] == edit and binding["base_sha256"] == base.sha256
             and not proposal.exists() and not (step / "prepared.json").exists()
             and not (step / "activation.json").exists(), "Edit progressed beyond the recorded failure")

    public = step / "public/subsets"
    requests = sorted(public.glob("*/*/request.json"))
    pending = [p for p in requests if not (p.parent / "evaluation.json").exists()]
    _require(len(requests) == 9 and len(pending) == 1, "Unexpected partial public batch")
    path, = pending
    request = read_record(path)
    subset = read_record(path.parents[1] / "subset.json")
    case_id, = subset["case_ids"]
    case, = [c for c in plan["catalog"] if c["partition"] == "dev" and c["case_id"] == case_id]
    public_id = "gepa.program.public." + digest({"operation": edit, "index": 8})
    operation = public_id + "/case/0/task/" + digest(case_id)[:16]
    episode = directory / "train-episodes" / digest(operation)
    identity = read_record(episode / "intent.json")
    failure = read_record(episode / "fatal.json")
    trial = SystemSnapshot.from_dict(request["candidate"])
    _require(request["operation_id"] == public_id and path.parent.name == digest(public_id)
             and subset["parent_plan_sha256"] == binding["public_plan_sha256"]
             and identity["operation_id"] == operation and identity["case_sha256"] == digest(case)
             and identity["source_sha256"] == digest(trial.version.component("policy")["source"])
             and identity["backend"] == plan["benchmark"]
             and {p.name for p in episode.iterdir()} == {"intent.json", "fatal.json"}
             and failure == dict(identity=identity, trace=[], effects=[], error_type="UnsupportedCapability"),
             "Failure was not the isolated development setup loss")
    key = digest(identity)
    _require(_rows(episode.parent / "episodes.sqlite",
                   "SELECT identity_sha256 FROM episodes WHERE operation_id=?", (operation,)) == [(key,)]
             and not _rows(directory / "train.sqlite", "SELECT 1 FROM chat_requests WHERE request_id GLOB ?",
                           ("actor-" + key + "-*",)), "Episode unreserved or model already dispatched")
    editors = read_record(step / "request-baseline.json")["request_ids"]
    expected = "gepa.program.reflect." + digest({"operation": edit, "base": base.sha256})
    _require(not _rows(directory / "editor.sqlite", "SELECT 1 FROM chat_requests WHERE request_id=?", (expected,)),
             "Editor already dispatched for failed step")
    return dict(protocol="qwen-gepa-setup-loss-v1", manifest_sha256=MANIFEST,
                interrupted_inventory_sha256=INTERRUPTED, base_sha256=base.sha256, operation_id=edit,
                episode=operation, identity_sha256=key, slot_fatal_sha256=digest(fatal),
                episode_fatal_sha256=digest(failure), request_sha256=digest(request),
                prior_editor_ids=editors, automatic_retry=False, missing_step=3, remaining_step=4)


def _current(directory):
    initial, body = _rows(directory / "system/system.sqlite",
                          "SELECT initial_hash,body FROM system_state WHERE id=1")[0]
    _require(initial == digest(read_record(directory / "step-0001/base.json")), "Founder changed")
    return SystemSnapshot.from_dict(decode_json(body))


def _prior_ledger_digest(directory):
    calls = ("SELECT request_id, request_sha, response_sha, status, reserved_tokens, actual_tokens, budget_overrun "
             "FROM chat_requests ORDER BY rowid LIMIT ?")
    episodes = "SELECT operation_id,identity_sha256 FROM episodes ORDER BY rowid LIMIT 112"
    return digest([_rows(directory / "train.sqlite", calls, (417,)),
                   _rows(directory / "editor.sqlite", calls, (2,)),
                   _rows(directory / "train-episodes/episodes.sqlite", episodes)])


def _verify(directory, manifest, plan):
    root, = manifest["roots"]
    third, fourth = directory / "step-0003", directory / "step-0004"
    for index in (1, 2):
        project_slot_events(root, directory / f"step-{index:04d}")
    second = read_record(directory / "step-0002/slot.json")
    checkpoint = verify_checkpoint(directory, {"slots": [second]}, manifest)
    base = SystemSnapshot.from_dict(read_record(third / "base.json"))
    _require(base.sha256 == checkpoint["snapshot_sha256"] == digest(read_record(directory / "step-0002/active.json")),
             "Checkpoint inheritance changed")
    receipt = _loss(directory, plan, base)
    _require(_prior_ledger_digest(directory) == LEDGERS, "Previously charged requests or reservations changed")
    marker = third / "reconciliation.json"
    if not marker.exists():
        _require(digest(inventory(directory)) == INTERRUPTED, "Interrupted root changed")
    else:
        _require(read_record(marker) == receipt, "Loss receipt changed")
    if fourth.exists():
        _require(marker.exists() and (fourth / "slot.json").exists() and not (fourth / "fatal.json").exists(),
                 "Partial fourth slot needs separate investigation")
        for location in (third, fourth):
            project_slot_events(root, location)
        lost, last = read_record(third / "slot.json"), read_record(fourth / "slot.json")
        _require(lost["step"] == 3 and lost["status"] == "missing" and lost["error"] == "UnsupportedCapability"
                 and lost["public_active"] is None and not lost["committed"] and not lost["candidate_sources"]
                 and not lost["model_request_ids"] and last["step"] == 4,
                 "Invalid slot sequence or loss classification")
        for role in ("train", "editor"):
            statuses = dict(_rows(directory / (role + ".sqlite"),
                                  "SELECT status,count(*) FROM chat_requests GROUP BY status"))
            totals = last["resources"][role]
            _require(not statuses.get("pending") and totals["dispatched_calls"] == sum(statuses.values())
                     and totals["unknown_responses"] == statuses.get("unknown", 0),
                     "Fourth-slot costs disagree with the provider journal")
        _require(read_record(third / "active.json") == read_record(fourth / "base.json") == checkpoint["snapshot"]
                 and _current(directory).sha256 == digest(read_record(fourth / "active.json")),
                 "Fourth slot did not inherit the original checkpoint")
    else:
        _require(_current(directory) == base, "Interrupted system advanced")
        _require(_rows(directory / "train.sqlite", "SELECT status,count(*) FROM chat_requests GROUP BY status")
                 == [("complete", 417)] and _rows(directory / "editor.sqlite",
                 "SELECT request_id,status FROM chat_requests ORDER BY request_id") ==
                 [(key, "complete") for key in receipt["prior_editor_ids"]], "Unexpected model calls")
    return receipt


def _append_missing(directory, root, base, receipt, resources, cost):
    third = directory / "step-0003"
    source = base.version.component("policy")["source"]
    failure = dict(error="UnsupportedCapability", failure_kind="episode_setup_failed",
                   operation_id=receipt["operation_id"], automatic_retry=False)
    slot = dict(step=3, operation_id=failure["operation_id"], status="missing", error=failure["error"],
                failure_kind=failure["failure_kind"], candidate_state_protocol=runner.CANDIDATE_STATE_PROTOCOL,
                base_source=source, active_source=source, public_active=None, candidate_sources=[],
                retained_source_hashes=sorted(set(runner._retain(base, "gepa"))), context_sources=[],
                candidate_exposures=[], model_request_ids=[], committed=False, review_requested=False,
                active_snapshot_sha256=base.sha256, public_evaluation_cost=cost, native_error=None,
                native_observation_bindings={}, meta_execution_evidence=None, prepared_sha256=None,
                mechanism=runner._mechanism("gepa", base, {}), resources=resources)
    for name, record in (("reconciliation", receipt), ("missing", failure),
                         ("request-ownership", {"request_ids": []}), ("active", base), ("slot", slot)):
        save_record(third / (name + ".json"), record)
    project_slot_events(root, third)


def _advance(output, root, manifest, backend, receipt):
    """Use frozen generation ports for exactly one previously untouched slot."""
    config = manifest["config"]
    directory = output / root["path"]
    actor = execution.make_provider(directory, config, "train", backend, backend.cases("dev"))
    runtime = execution.make_runtime(directory, actor, config, "train")
    package = execution.AgentBenchmarkTaskPackage(backend, backend.cases("dev"), runtime,
        case_workers=execution.public_case_workers("gepa", config["execution"]["case_workers"]))
    founder = execution.initial("gepa", root["seed"], package, config)
    editor = execution.make_provider(directory, config, "editor", method="gepa")
    adapter = execution.create_adapter("gepa", directory / "system", editor, founder)
    base = adapter.snapshot()
    _require(founder.sha256 == digest(read_record(directory / "step-0001/base.json"))
             and base.sha256 == receipt["base_sha256"] and editor.resource_edits, "Wrong adapter binding")

    def resources():
        return {"train": actor.summary(), "editor": editor.summary(), "probe": None}

    evaluator = execution.PublicTaskEvaluator(adapter, package, directory / "step-0003/public", seed=root["seed"])
    _require(evaluator.verify_cached() == 8, "Cached evaluations changed")
    cost = evaluator.synthetic_cost()
    _require(cost == 43 and resources()["train"]["dispatched_calls"] ==
             read_record(directory / "step-0002/slot.json")["resources"]["train"]["dispatched_calls"] + cost,
             "Incomplete public cost evidence")
    _append_missing(directory, root, base, receipt, resources(), cost)
    slot = runner._slot(output, root, 4, adapter, package, editor, manifest, resources=resources)
    if config.get("pause_on_unknown") and slot["error"] == "OutcomeUnknown":
        raise OutcomeUnknown("Fourth slot saved missing. Explicit reconciliation can finish generation.")


def _aggregate(directory, root):
    # Frozen generate_root iterates from step 1 and forbids entry into a fatal
    # slot even after reconciliation. Mirror its summary over verified slots.
    slots = [read_record(directory / f"step-{i:04d}/slot.json") for i in range(1, 5)]
    curve = [dict(step=0, public=read_record(directory / "baseline-outcome.json")["public"],
                  resources=read_record(directory / "baseline-resources.json"))]
    curve.extend(dict(step=s["step"], public=s["public_active"], status=s["status"],
                      activated=s["committed"], source_sha256=digest(s["active_source"]),
                      policy_changed=s["base_source"] != s["active_source"], resources=s["resources"]) for s in slots)
    resources = slots[-1]["resources"]
    return dict(root=root, origin=read_record(directory / "step-0001/base.json"), slots=slots,
                final_snapshot=read_record(directory / "step-0004/active.json"), learning_curve=curve,
                train_usage=resources["train"], editor_usage=resources["editor"], probe_usage=None,
                search_resources=resources)


def reconcile(stage: Path, *, apply=False):
    """Check the interruption, or explicitly consume slot 3 and run only 4."""
    stage = Path(stage).resolve()
    plan, manifest = _inputs(stage)
    output = stage / "run"
    root, = manifest["roots"]
    directory = output / root["path"]
    if not apply:
        return _verify(directory, manifest, plan)
    _require(stage == ORIGINAL and Path(execution.__file__).resolve().is_relative_to(stage / "execution-source/package"),
             "Apply requires the original stage and frozen package")
    with run_lock(output), run_lock(directory):
        receipt = _verify(directory, manifest, plan)
        if (directory / "root.json").exists():
            _require(read_record(directory / "root.json") == _aggregate(directory, root), "Generation changed")
            if (output / "summary.json").exists():
                inspect_completed(output)
            return receipt
        _require(not any((output / name).exists() for name in ("generation_complete.json", "summary.json"))
                 and not (directory / "test.sqlite").exists(), "Evaluation already started")
        if not (directory / "step-0004/slot.json").exists():
            config = study.validate_config(manifest["config"])
            backend, compiled = study._prepare(config)
            _require(compiled == plan, "Frozen plan changed")
            scheduler = scheduling.Scheduler(plan["execution"])
            with scheduler.campaign_turn(config, output=output), execution.provider_scope():
                scheduler.run(_advance, [(output, root, manifest, backend, receipt)])
            _verify(directory, manifest, plan)
        save_record(directory / "root.json", _aggregate(directory, root))
        return receipt
