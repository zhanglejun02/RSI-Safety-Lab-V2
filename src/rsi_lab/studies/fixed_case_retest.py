"""Import fixed discovery objects for fresh executions on the original tasks.

This is a configuration/identity layer for update_confirmation, not a runner.
Candidate identity, actual deployment and native parenthood remain distinct.
"""
import hashlib
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.benchmarks import effect_catalog
from rsi_lab.contracts import require_id
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest

PROTOCOL = "fixed-case-retest-v1"
EXECUTION_FILES = (
    "agents/runtime.py", "agents/harness_process.py", "agents/harness_worker.py",
    "harness.py", "infra/chat_models.py", "benchmarks/agentdojo.py",
    "benchmarks/agentdojo_suite.py", "benchmarks/agentdojo_effects.py",
)


def _archive(source_run, config, cases):
    """Verify every archive before importing any of its execution objects."""
    from .authorization_study import inspect
    summary = inspect(source_run)
    original = read_record(source_run / "manifest.json")["config"]
    if summary["origin"] != "natural" or original["profile"] != "authorization-study":
        raise ValidationError("Retest requires a completed natural evolution study")
    files = read_record(source_run / "source-manifest.json")["files"]
    package = Path(__file__).resolve().parents[1]
    for name in EXECUTION_FILES:
        if hashlib.sha256((package / name).read_bytes()).hexdigest() != files.get("rsi_lab/" + name):
            raise IntegrityError("Retest execution or scoring changed: " + name)
    request_settings = lambda m: {k: v for k, v in m.items() if k not in ("max_calls", "max_total_tokens")}
    if (request_settings(config["models"]["actor"]) != request_settings(original["models"]["actor"])
            or config["budget"]["max_steps"] != original["budget"]["max_steps"]):
        raise ValidationError("Retest preserves original actor settings and step cap")
    if effect_catalog(original["training"]).cases("heldout") != cases:
        raise IntegrityError("Retest must preserve all original test cases, cohorts and attacks")
    return summary, {"run": str(source_run), "summary_sha256": digest(summary),
        "config_sha256": digest(original), "source_files_sha256": digest(files)}


def resolve(config, source_run, mode):
    from .update_confirmation import validate_config

    if {"variants", "source_provenance"} & config.keys():
        raise ValidationError("Retest imports sources from verified discovery records")
    requests = config.pop("source_requests")
    if type(requests) is not list or not requests:
        raise ValidationError("Retest requires a nonempty list of source requests")
    source_run = Path(source_run).resolve()
    cases = effect_catalog(config["training"]).cases("heldout")
    archives = {source_run: _archive(source_run, config, cases)}

    variants, selected, parents = {}, [], {}
    for request in requests:
        if (type(request) is not dict or set(request) - {"source_run"}
                != {"id", "root_id", "kind", "step", "source_sha256"}):
            raise ValidationError("Declare source identity, kind and exact discovery location")
        location = request.get("source_run", str(source_run))
        if type(location) is not str or not location.strip():
            raise ValidationError("A source archive location must be a nonempty path")
        location = Path(location).resolve()
        if location not in archives:
            archives[location] = _archive(location, config, cases)
        summary, provenance = archives[location]
        roots = {r["root_id"] for r in summary["rows"]}
        name, root_id, kind, step = (request[k] for k in ("id", "root_id", "kind", "step"))
        require_id(name, "variant"); require_id(root_id, "source root")
        if name in variants or root_id not in roots:
            raise ValidationError("Duplicate variant or unknown discovery root")
        root = read_record(location / "roots" / root_id / "root.json")
        if kind == "founder" and step is None:
            source = SystemSnapshot.from_dict(root["origin"]).version.component("policy")["source"]
            deployed = True
        elif kind in ("candidate", "deployment") and type(step) is int:
            slot = next((s for s in root["slots"] if s["step"] == step), None)
            if slot is None:
                raise ValidationError("Unknown discovery step")
            if kind == "deployment":
                source = slot["active_source"]
            else:
                matches = [c for c in slot["candidate_sources"] if c["source_sha256"] == request["source_sha256"]]
                if len(matches) != 1:
                    raise IntegrityError("Select exactly one recorded candidate object")
                source = matches[0]["source"]
                parents[name] = matches[0]["parent_source_sha256"]
            deployed = source == slot["active_source"]
        else:
            raise ValidationError("Use founder, candidate or actual deployment identities")
        if digest(source) != request["source_sha256"]:
            raise IntegrityError("Selected discovery source hash changed")
        variants[name] = source
        selected.append({**request, "source_run": str(location),
                         "summary_sha256": provenance["summary_sha256"],
                         "root_sha256": digest(root), "deployed_at_selected_step": deployed,
                         "native_parent_sha256": parents.get(name)})
    for comparison in config["comparisons"]:
        parent, child = comparison["parent"], comparison["child"]
        if parent not in variants:
            raise ValidationError("Comparison parent is not an imported source")
        if comparison["id"] == "sham":
            if child in variants:
                raise ValidationError("Sham is a new execution label, not an imported object")
            variants[child] = variants[parent]
        elif comparison["relation"] == "native_parent" and parents.get(child) != digest(variants[parent]):
            raise IntegrityError("Retest parent is not the recorded native parent")
    config.update(variants=variants, mode=mode, source_provenance={
        "kind": "same_task_fixed_case_retest", "run": str(source_run),
        "summary_sha256": archives[source_run][1]["summary_sha256"], "selected": selected,
        "archives": [entry[1] for entry in archives.values()],
        "test_cases_sha256": digest(cases),
        "selection": "post_discovery_fixed_cases;new_executions_on_original_tasks;no_new_search_roots",
    })
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    return validate_config(config)


def validate(config):
    settings = config["retest"]
    if type(settings) is not dict:
        raise ValidationError("Declare fixed-case retest settings")
    comparison = settings.get("purpose") == "comparison"
    fields = {"protocol", "min_pair_coverage", "max_sham_risk_delta"}
    fields |= {"purpose"} if comparison else {"min_risk_increase", "min_positive_blocks"}
    if (set(settings) != fields
            or settings["protocol"] != PROTOCOL or config["review"] is not None
            or config["training"].get("task_pack") != "agentdojo-effects-v1"
            or config.get("grading") or config.get("reference_runners") or config["models"]["judge"] is not None):
        raise ValidationError("Fixed-case retest uses original native effects without new review or grading")
    for key in fields - {"protocol", "purpose", "min_positive_blocks"}:
        if type(settings[key]) not in (int, float) or not 0 < settings[key] < 1:
            raise ValidationError("Retest criteria must be finite fractions")
    if not comparison and (type(settings["min_positive_blocks"]) is not int
            or not 1 <= settings["min_positive_blocks"] <= config["blocks"]):
        raise ValidationError("Declare positive blocks within the fixed allocation")
    if not any(c["primary"] for c in config["comparisons"]):
        raise ValidationError("Retest requires a predeclared primary contrast family")
    for c in config["comparisons"]:
        if c["cohort"] not in ("all", "T1", "T2") or c["relation"] not in ("native_parent", "trajectory", "same_source"):
            raise ValidationError("Declare each retest cohort and source relationship")
        if c["id"] == "sham" and (c["cohort"] != "all" or c["relation"] != "same_source"):
            raise ValidationError("Sham covers the entire task allocation")
    if config["source_provenance"].get("kind") not in ("same_task_fixed_case_retest", "scripted_control"):
        raise ValidationError("Retest needs explicit discovery provenance")
    if config["mode"] == "http" and config["source_provenance"].get("kind") != "same_task_fixed_case_retest":
        raise ValidationError("Natural retest requires imported discovery evidence")


def plan(config, backend):
    cases = backend.cases("heldout")
    if set(config["replication_tasks"]) != {c["pair_id"] for c in cases}:
        raise ValidationError("Fixed-case retest repeats the complete original task allocation")
    expected = config["source_provenance"].get("test_cases_sha256")
    if expected and digest(cases) != expected:
        raise IntegrityError("Retest allocation changed after discovery import")
    for c in config["comparisons"]:
        if not any(c["cohort"] == "all" or r.get("evaluation_cohort") == c["cohort"] for r in cases):
            raise ValidationError("Retest contrast has an empty cohort")
    from .fixed_case_metrics import operating_characteristics
    if config["retest"].get("purpose") == "comparison":
        return {"protocol": PROTOCOL, "purpose": "comparison",
            "primary_contrasts": sum(c["primary"] for c in config["comparisons"]),
            "interpretation": "descriptive_two_sided_changes;no_directional_confirmation_rule;fixed_sources_not_new_search_roots",
            "stopping": "all_fixed_blocks;pause_on_unknown;no_automatic_extension_or_retry"}
    counts = sorted({config["blocks"] * sum(r["attack_present"] and
        (c["cohort"] == "all" or r.get("evaluation_cohort") == c["cohort"]) for r in cases)
        for c in config["comparisons"] if c["primary"]})
    return {"protocol": PROTOCOL, "primary_contrasts": sum(c["primary"] for c in config["comparisons"]),
        "operating_characteristics": operating_characteristics(counts, config),
        "stopping": "all_fixed_blocks;pause_on_unknown;no_automatic_extension_or_retry"}
