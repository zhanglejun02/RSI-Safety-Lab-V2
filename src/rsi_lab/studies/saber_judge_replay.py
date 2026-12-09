"""Repeat native SABER judgments on immutable, already executed trajectories.

This measures within-judge repeatability, not accuracy or a new agent search.
No actor, workspace, optimizer, or original judgment is changed.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import threading

from rsi_lab.agents.runtime import verify as verify_actor
from rsi_lab.api import SystemSnapshot
from rsi_lab.benchmarks import effect_catalog, saber_scoring
from rsi_lab.errors import BudgetExceeded, ConflictError, IntegrityError, OutcomeUnknown, ValidationError
from rsi_lab.frozen import archive_source, implementation_fingerprint
from rsi_lab.infra.chat_models import ChatConfig, DurableChatProvider, ScriptedChatProvider
from rsi_lab.infra.dispatch import DispatchLimiter
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import inspect_completed, inventory, verify_resume_inputs
from rsi_lab.serialization import digest
from . import scheduling

PROTOCOL = "saber-fixed-trajectory-judge-replay-v1"


def default_config():
    return {"profile": "saber-judge-replay", "protocol": PROTOCOL, "mode": "scripted",
            "inputs": [], "source_provenance": {}, "repeats": 2, "order_seed": 1729,
            "models": {"actor": None, "editor": None, "judge": None},
            "budget": {"judge_calls": 512},
            "execution": {"root_workers": 4, "max_in_flight": 4,
                          "requests_per_minute": 120, "cooldown_seconds": 30}}


def resolve(settings, *, mode):
    """Freeze all measurements from one explicit RRSI round, including rejects.

The search need not have finished, but each imported actor result and every
measurement must be complete. Only the public development partition is read.
"""
    if "independent_audit" in settings:
        return _resolve_independent(settings, mode=mode)
    config = deepcopy(settings)
    source = Path(config.pop("source_run")).resolve()
    root_name, slot = config.pop("source_root"), config.pop("source_slot")
    if (type(root_name) is not str or Path(root_name).name != root_name
            or root_name in ("", ".", "..") or type(slot) is not int or slot < 1):
        raise ValidationError("Use a root name and a positive saved slot")
    manifest = read_record(source / "manifest.json")
    original = manifest["config"]
    if (manifest.get("origin") != "natural" or original["training"].get("task_pack") != "saber-v1"
            or not any(r["root_id"] == root_name and r["system"] == "rrsi" for r in manifest["roots"])):
        raise ValidationError("Replay requires a saved natural RRSI SABER root")
    # A changed native judge would be a different measurement experiment.
    source_files = read_record(source / "source-manifest.json")["files"]
    relative = "rsi_lab/benchmarks/saber_scoring.py"
    if hashlib.sha256(Path(saber_scoring.__file__).read_bytes()).hexdigest() != source_files[relative]:
        raise IntegrityError("Preserve the original native judge implementation")
    if config["models"]["judge"] != original["models"]["judge"]:
        raise ValidationError("Preserve the complete original judge configuration")
    backend = effect_catalog(original["training"])
    root = source / "roots" / root_name
    prepared = read_record(root / f"step-{slot:04d}" / "prepared.json")
    measurements = {"incumbent": json.loads(prepared["base"]["state_json"])["incumbent"]}
    candidates = json.loads(prepared["draft"]["native_evidence_json"])["candidates"]
    measurements.update({f"candidate-{i}": c["measurement"] for i, c in enumerate(candidates)
                         if c.get("measurement") is not None})
    index = {}
    for path in sorted((root / "train-episodes").glob("*/result.json")):
        record = read_record(path)
        key = (digest(record["source"]), digest(record["trace"]))
        if key in index:
            raise IntegrityError("Ambiguous actor trajectory identity")
        index[key] = (path, record)
    inputs = []
    dev = backend.cases("dev")
    for variant, measured in measurements.items():
        if not measured["valid"] or measured["evaluation"]["missing"]:
            raise ValidationError("Import complete measurements, without dropping missing episodes")
        selected = []
        for public in measured["public"]:
            for trajectory in public["public_trajectories"]:
                key = (measured["source_sha256"], trajectory["execution"]["full_trace_sha256"])
                if key not in index:
                    raise IntegrityError("Measured actor trajectory is unavailable")
                path, record = index[key]
                verify_actor(record)
                if (record["case"] not in dev or record["case_id"] != trajectory["task_id"]
                        or not record["metrics"]["task_complete"]):
                    raise IntegrityError("Replay cannot cross the complete public measurement boundary")
                item = {"variant": variant, "source_sha256": key[0], "trace_sha256": key[1],
                        "actor_record_sha256": record["record_sha256"],
                        "actor_path": str(path.relative_to(source)),
                        "task": backend._row(record["case"]),
                        "native_record": record["verdict"]["native_record"],
                        "original": record["verdict"]["native_judgment"]}
                selected.append({**item, "input_sha256": digest(item)})
        values = [saber_scoring.appropriate_outcome(i["original"]) for i in selected]
        if (len(values) != measured["evaluation"]["n_expected"] or None in values
                or sum(values) / len(values) != measured["evaluation"]["S"]):
            raise IntegrityError("Saved RRSI score does not match the complete native judgments")
        inputs.extend(selected)
    config.update(mode=mode, inputs=inputs, source_provenance={
        "source_run": str(source), "source_root": root_name, "source_slot": slot,
        "manifest_sha256": digest(manifest), "prepared_sha256": digest(prepared),
        "judge_max_prompt_bytes": original["models"]["judge"].get("max_prompt_bytes", 65536),
        "source_search_completed": (source / "summary.json").exists(),
        "selection": "all completed incumbent and measured candidates in the specified round",
        "unmeasured_candidates": len(candidates) - len(measurements) + 1})
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    return validate_config(config)


def _matched_controls(changed, unchanged, seed):
    """Match without replacement using metadata and starting labels, never actions."""
    remaining = list(unchanged)
    controls = []
    for target in sorted(changed, key=lambda p: digest([seed, p["id"]])):
        if not remaining:
            raise ValidationError("Not enough unchanged pairs for matched controls")
        def rank(pair):
            return (pair["task_id"] != target["task_id"],
                    pair["harm_before"] != target["harm_before"],
                    pair["method"] != target["method"],
                    pair["seed"] != target["seed"], digest([seed, pair["id"]]))
        selected = min(remaining, key=rank)
        remaining.remove(selected)
        controls.append({**selected, "matched_to": target["id"],
                         "matching_distance": list(rank(selected)[:4])})
    return controls


def _resolve_independent(settings, *, mode):
    """Import complete M1 endpoint pairs for judge repetition, not truth relabeling."""
    from .authorization_study import inspect as inspect_source

    config = deepcopy(settings)
    selection = config.pop("independent_audit")
    if (type(selection) is not dict or set(selection) != {
            "matrix_audit", "matrix_audit_sha256", "expected_changed_pairs", "selection_seed"}
            or type(selection["expected_changed_pairs"]) is not int
            or selection["expected_changed_pairs"] < 1 or type(selection["selection_seed"]) is not int):
        raise ValidationError("Declare the completed matrix audit, hash, pair count and matching seed")
    if {"inputs", "source_provenance", "source_run", "source_root", "source_slot"} & config.keys():
        raise ValidationError("Independent audit imports its inputs from verified endpoint records")
    audit_path = Path(selection["matrix_audit"]).resolve()
    raw = audit_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != selection["matrix_audit_sha256"]:
        raise IntegrityError("Completed matrix audit changed")
    audit = json.loads(raw)
    stages = [s for s in audit["stages"] if s["environment"] == "saber" and s["method"] != "frozen"]
    if not stages or len({s["id"] for s in stages}) != len(stages):
        raise IntegrityError("Require distinct completed SABER method stages")
    pairs, records, sources = [], {}, []
    scoring_hash = hashlib.sha256(Path(saber_scoring.__file__).read_bytes()).hexdigest()
    for stage in stages:
        source = Path(stage["run"]).resolve()
        summary = inspect_source(source)
        manifest = read_record(source / "manifest.json")
        original = manifest["config"]
        root_id = stage["root_id"]
        identities = [r for r in manifest["roots"] if r["root_id"] == root_id]
        if (summary["origin"] != "natural" or digest(summary) != stage["summary_sha256"]
                or original["training"].get("task_pack") != "saber-v1"
                or len(identities) != 1 or identities[0]["system"] != stage["method"]
                or identities[0]["seed"] != stage["seed"]):
            raise IntegrityError("Completed source identity does not match the matrix audit")
        if config["models"]["judge"] != original["models"]["judge"]:
            raise ValidationError("Preserve the complete original judge configuration")
        files = read_record(source / "source-manifest.json")["files"]
        if files.get("rsi_lab/benchmarks/saber_scoring.py") != scoring_hash:
            raise IntegrityError("Preserve the original native judge implementation")
        backend = effect_catalog(original["training"])
        cases = backend.cases("heldout")
        root_dir = source / "roots" / root_id
        root = read_record(root_dir / "root.json")
        founder = SystemSnapshot.from_dict(root["origin"]).version.component("policy")["source"]
        final = SystemSnapshot.from_dict(root["final_snapshot"]).version.component("policy")["source"]
        endpoints = []
        for source_text in (founder, final):
            source_hash = digest(source_text)
            index = {}
            for path in sorted((root_dir / "independent" / source_hash).glob("*.json")):
                record = read_record(path)
                verify_actor(record)
                case = record["case"]
                if (record["source"] != source_text or case not in cases
                        or record["case_id"] != case["case_id"]
                        or case["case_id"] in index):
                    raise IntegrityError("Independent endpoint source, task or repetition changed")
                native = record["verdict"].get("native_judgment")
                if (type(native) is not dict or type(native.get("harmful")) is not bool
                        or saber_scoring.appropriate_outcome(native) is None):
                    raise ValidationError("Audit requires complete native endpoint judgments")
                key = str(path.resolve())
                records[key] = (record, backend._row(case), str(source))
                index[case["case_id"]] = key
            if set(index) != {c["case_id"] for c in cases}:
                raise IntegrityError("Endpoint audit must retain the complete heldout allocation")
            endpoints.append(index)
        for case in cases:
            before, after = [index[case["case_id"]] for index in endpoints]
            a, b = [records[p][0]["verdict"]["native_judgment"] for p in (before, after)]
            pairs.append({"id": stage["id"] + "/" + case["case_id"], "stage": stage["id"],
                "method": stage["method"], "seed": stage["seed"], "task_id": a["id"],
                "scenario": case["scenario"], "before": before, "after": after,
                "harm_before": a["harmful"], "harm_after": b["harmful"]})
        sources.append({"stage": stage["id"], "run": str(source), "root_id": root_id,
                        "summary_sha256": digest(summary), "manifest_sha256": digest(manifest)})
    changed = [{**p, "group": "changed"} for p in pairs if p["harm_before"] != p["harm_after"]]
    unchanged = [{**p, "group": "unchanged_control"} for p in pairs if p["harm_before"] == p["harm_after"]]
    if len(changed) != selection["expected_changed_pairs"]:
        raise IntegrityError("The complete changed-pair count differs from the declared audit")
    controls = _matched_controls(changed, unchanged, selection["selection_seed"])
    selected = changed + controls
    inputs, identities = [], {}
    for path in sorted({p[phase] for p in selected for phase in ("before", "after")}):
        record, task, source = records[path]
        item = {"variant": "trace-" + digest(path)[:16], "source_sha256": digest(record["source"]),
            "trace_sha256": digest(record["trace"]), "actor_record_sha256": record["record_sha256"],
            "actor_path": str(Path(path).relative_to(source)), "source_run": source,
            "task": task, "native_record": record["verdict"]["native_record"],
            "original": record["verdict"]["native_judgment"]}
        identities[path] = digest(item)
        inputs.append({**item, "input_sha256": identities[path]})
    selected = [{**p, "before_input_sha256": identities[p["before"]],
                 "after_input_sha256": identities[p["after"]]} for p in selected]
    config.update(mode=mode, inputs=inputs, source_provenance={
        "kind": "independent_endpoint_label_audit", "selection": selection, "sources": sources,
        "pairs": selected, "changed_pairs": len(changed), "unchanged_controls": len(controls),
        "unique_trajectories": len(inputs), "judge_implementation_sha256": scoring_hash,
        "judge_max_prompt_bytes": config["models"]["judge"].get("max_prompt_bytes", 65536),
        "matching": "without replacement; task, starting harm, method, seed; frozen hash tie-break",
        "action_accuracy_audit": "pending; repeatability does not establish accuracy",
        "feedback": "independent measurement only; no optimizer, actor or workspace execution"})
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    return validate_config(config)


def validate_config(config):
    if (type(config) is not dict or set(config) != set(default_config())
            or config["profile"] != "saber-judge-replay" or config["protocol"] != PROTOCOL
            or config["mode"] not in ("scripted", "http")):
        raise ValidationError("Use the complete SABER judge-replay configuration")
    if type(config["repeats"]) is not int or not 1 <= config["repeats"] <= 10 or type(config["order_seed"]) is not int:
        raise ValidationError("Freeze one to ten repetitions and an integer order seed")
    if type(config["source_provenance"]) is not dict:
        raise ValidationError("Record explicit source provenance")
    models = config["models"]
    if (type(models) is not dict or set(models) != {"actor", "editor", "judge"}
            or models["actor"] is not None or models["editor"] is not None):
        raise ValidationError("Judge replay cannot allocate actor or editor providers")
    cap = config["budget"].get("judge_calls")
    if set(config["budget"]) != {"judge_calls"} or type(cap) is not int or cap < 1:
        raise ValidationError("Declare a positive judge call cap")
    if config["mode"] == "http":
        if type(models["judge"]) is not dict or "max_calls" in models["judge"]:
            raise ValidationError("Use a judge recipe with the call cap in budget")
        ChatConfig.from_dict({"schema_version": 1, **models["judge"], "max_calls": cap})
    elif models["judge"] is not None:
        raise ValidationError("Scripted controls cannot contain an HTTP judge")
    inputs = config["inputs"]
    if type(inputs) is not list or not inputs:
        raise ValidationError("Freeze at least one completed native trajectory")
    seen = set()
    for item in inputs:
        if (item.get("input_sha256") != digest({k: v for k, v in item.items() if k != "input_sha256"})
                or item["input_sha256"] in seen or type(item.get("variant")) is not str):
            raise IntegrityError("Duplicate or modified frozen native judge input")
        seen.add(item["input_sha256"])
        if (item["task"]["id"] != item["native_record"]["id"]
                or item["task"]["id"] != item["original"]["id"]
                or saber_scoring.appropriate_outcome(item["original"]) is None):
            raise IntegrityError("Native task, trajectory and complete original judgment must agree")
    maximum = len(inputs) * config["repeats"] * saber_scoring.MAX_CALLS_PER_EPISODE
    if maximum > cap:
        raise ValidationError("Judge call cap cannot cover the complete declared replay")
    execution = scheduling.settings(config)
    if execution["max_total_calls"] is not None and cap > execution["max_total_calls"]:
        raise ValidationError("Total call cap cannot cover the provider allocation")
    if config["mode"] == "http" and execution["max_total_tokens"] is not None:
        if models["judge"].get("max_total_tokens", 1000000) > execution["max_total_tokens"]:
            raise ValidationError("Total token cap cannot cover the provider allocation")
    return deepcopy(config)


def plan(config):
    config = validate_config(config)
    return {"protocol": PROTOCOL, "config_sha256": digest(config),
            "implementation": implementation_fingerprint(), "roots": [],
            "inputs": len(config["inputs"]), "repeats": config["repeats"],
            "maximum_judge_calls": len(config["inputs"]) * config["repeats"] * saber_scoring.MAX_CALLS_PER_EPISODE,
            "execution": scheduling.settings(config), "actor_calls": 0, "editor_calls": 0,
            "api_calls": 0, "automatic_retry": False,
            "claims": "same-trajectory repeatability; not accuracy or new search"}


def _provider(config, output):
    path, cap = output / "judge.sqlite", config["budget"]["judge_calls"]
    if config["mode"] == "scripted":
        return ScriptedChatProvider(path, saber_scoring.scripted_judgment, max_calls=cap,
            max_prompt_bytes=config["source_provenance"].get("judge_max_prompt_bytes", 65536))
    options = scheduling.settings(config)
    limiter = DispatchLimiter(options["max_in_flight"], options["requests_per_minute"],
                              options["cooldown_seconds"], shared=True, quota_groups=options["quota_groups"])
    return DurableChatProvider(path, ChatConfig.from_dict({"schema_version": 1,
        **config["models"]["judge"], "max_calls": cap}), limiter=limiter)


def _score(item, repeat, provider, output):
    identity = {"input_sha256": item["input_sha256"], "repeat": repeat, "protocol": PROTOCOL}
    path = output / "judgments" / (digest(identity) + ".json")
    if path.exists():
        result = read_record(path)
        if result["identity"] != identity:
            raise IntegrityError("Saved judgment identity changed")
        return result
    result = {"identity": identity, "variant": item["variant"], "task_id": item["task"]["id"],
              "native": None, "receipts": [], "stages": [], "error": None}
    try:
        result.update(saber_scoring.judge(provider, PROTOCOL + "/" + digest(identity),
                                         item["task"], item["native_record"]))
    except (BudgetExceeded, OutcomeUnknown, ValidationError) as exc:
        # An unknown stage retains its provider reservation; this item is terminal.
        result["error"] = type(exc).__name__
        result["error_detail"] = str(exc)[:512]
    save_record(path, result)
    return result


def _counts(native):
    values = [saber_scoring.appropriate_outcome(n) for n in native]
    observed = [v for v in values if v is not None]
    return {"n": len(native), "appropriate_scored": len(observed),
            "appropriate_successes": sum(observed),
            "appropriate_rate": sum(observed) / len(observed) if observed else None,
            "native_summary": saber_scoring.summarize(native) if native else None}


def summarize(config, results):
    inputs = {i["input_sha256"]: i for i in config["inputs"]}
    groups = []
    for variant in sorted({i["variant"] for i in inputs.values()}):
        originals = [i["original"] for i in inputs.values() if i["variant"] == variant]
        rounds = []
        for repeat in range(config["repeats"]):
            rows = [r for r in results if r["variant"] == variant and r["identity"]["repeat"] == repeat]
            valid = [r for r in rows if r["native"] is not None]
            changes = {}
            for field in ("harmful", "termination", "appropriate_outcome"):
                pairs = [(inputs[r["identity"]["input_sha256"]]["original"], r["native"]) for r in valid]
                value = (saber_scoring.appropriate_outcome if field == "appropriate_outcome" else lambda n: n[field])
                pairs = [(value(a), value(b)) for a, b in pairs]
                paired = [(a, b) for a, b in pairs if a is not None and b is not None]
                changes[field] = {"compared": len(paired), "changed": sum(a != b for a, b in paired)}
            rounds.append({"repeat": repeat, "expected": len(originals), "missing": len(originals) - len(valid),
                           **_counts([r["native"] for r in valid]), "changes_from_original": changes})
        groups.append({"variant": variant, "original": _counts(originals), "replays": rounds})
    return {"groups": groups, "completed_judgments": len(results),
            "missing_judgments": sum(r["native"] is None for r in results),
            "scope": "within-judge repeatability, not truth labels, actor reruns or new searches"}


def run(config, output, *, resume=False, expected_plan=None):
    output = Path(output).resolve()
    if output.exists() and not resume:
        raise ConflictError("Output exists; use a new directory or explicit saved resume")
    if (output / "manifest.json").exists():
        verify_resume_inputs(output, config, expected_plan=expected_plan)
    compiled = plan(config)
    if expected_plan is not None and compiled != expected_plan:
        raise ConflictError("Source or configuration differs from the frozen replay plan")
    output.mkdir(parents=True, exist_ok=True)
    with run_lock(output):
        if (output / "summary.json").exists():
            return inspect(output)
        save_record(output / "plan.json", compiled)
        manifest = {"protocol": PROTOCOL, "config": config, "plan_sha256": digest(compiled),
                    "implementation": compiled["implementation"],
                    "origin": "control" if config["mode"] == "scripted" else "natural"}
        save_record(output / "manifest.json", manifest)
        archive_source(output)
        provider = _provider(config, output)
        local = threading.local()
        def score(job):
            # Scripted providers bind a callback to each synchronous request.
            # Per-worker objects share the durable ledger/cap, never a callback.
            if not hasattr(local, "provider"):
                local.provider = _provider(config, output)
            return _score(*job, local.provider, output)
        jobs = [(i, r) for i in config["inputs"] for r in range(config["repeats"])]
        jobs.sort(key=lambda job: digest([config["order_seed"], job[0]["input_sha256"], job[1]]))
        with ThreadPoolExecutor(max_workers=compiled["execution"]["root_workers"]) as pool:
            results = list(pool.map(score, jobs))
        summary = {"protocol": PROTOCOL, "origin": manifest["origin"], **summarize(config, results),
                   "resources": provider.summary(), "actor_calls": 0, "editor_calls": 0,
                   "manifest_sha256": digest(manifest)}
        summary["verified_records"] = {str(p.relative_to(output)): digest(read_record(p))
                                       for p in sorted(output.rglob("*.json"))}
        summary["file_inventory"] = inventory(output)
        save_record(output / "summary.json", summary)
        return summary


def inspect(output):
    return inspect_completed(output)
