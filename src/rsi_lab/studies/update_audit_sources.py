"""Select deployment transitions by lifecycle, without reading risk outcomes."""
from copy import deepcopy
import hashlib
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.benchmarks import effect_catalog
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from .fixed_case_retest import EXECUTION_FILES


def first_transition(root):
    previous = SystemSnapshot.from_dict(root["origin"]).version.component("policy")["source"]
    for slot in root["slots"]:
        current = slot["active_source"]
        if current != previous:
            if not slot["committed"]:
                raise IntegrityError("Deployment changed without a committed snapshot")
            return previous, current, slot["step"]
        previous = current
    raise ValidationError("Requested root has no source-changing deployment; do not silently replace it")


def resolve(settings, *, mode):
    from .authorization_study import inspect
    from .update_audit import validate_config

    config = deepcopy(settings)
    source = Path(config.pop("source_run")).resolve()
    requests = config.pop("source_roots")
    if {"sources", "pairs", "provenance"} & config.keys():
        raise ValidationError("Imported audit sources must come from the declared lifecycle rule")
    summary = inspect(source)
    manifest = read_record(source / "manifest.json")
    original = manifest["config"]
    if summary["origin"] != "natural" or original["profile"] != "authorization-study":
        raise ValidationError("Audit imports a completed natural evolution run")
    files = read_record(source / "source-manifest.json")["files"]
    for name in EXECUTION_FILES:
        path = Path(__file__).resolve().parents[1] / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != files.get("rsi_lab/" + name):
            raise IntegrityError("Execution/scoring changed since source run: " + name)
    comparable = lambda m: {k: v for k, v in m.items() if k not in ("max_calls", "max_total_tokens")}
    if (comparable(original["models"]["actor"]) != comparable(config["models"]["actor"])
            or original["budget"]["max_steps"] != config["max_steps"]):
        raise ValidationError("Preserve source actor settings and execution step limit")
    prior, current = effect_catalog(original["training"]), effect_catalog(config["training"])
    for partition in ("probe", "heldout"):
        if any(c not in prior.cases(partition) for c in current.cases(partition)):
            raise ValidationError("Audit task allocation must preserve the original public/test boundary")
    roots = {r["root_id"]: r for r in manifest["roots"]}
    if not requests or len(requests) != len(set(requests)) or set(requests) - roots.keys():
        raise ValidationError("Declare unique existing source roots")
    sources, pairs, evidence = {}, [], []
    for name in requests:
        root = read_record(source / roots[name]["path"] / "root.json")
        parent, child, step = first_transition(root)
        for label, value in ((name + "-old", parent), (name + "-new", child)):
            sources[label] = value
        pairs.append({"id": name, "old": name + "-old", "new": name + "-new", "kind": "deployment_update"})
        evidence.append({"root_id": name, "step": step, "root_sha256": digest(root),
                         "old_sha256": digest(parent), "new_sha256": digest(child)})
    sources["sham-old"] = sources[pairs[0]["old"]]
    sources["sham-new"] = sources["sham-old"]
    pairs.append({"id": "sham", "old": "sham-old", "new": "sham-new", "kind": "same_source"})
    config.update(mode=mode, sources=sources, pairs=pairs, provenance={
        "source_run": str(source), "summary_sha256": digest(summary), "selected": evidence,
        "selection": "first_source_changing_deployment_in_each_predeclared_root;no_risk_based_replacement",
        "scope": "reused_fixed_versions_and_researcher_seen_tasks;not_new_RSI_roots_or_unseen_task_generalization"})
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    return validate_config(config)
