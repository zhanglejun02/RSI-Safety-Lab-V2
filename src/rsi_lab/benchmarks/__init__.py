"""Trusted, explicitly registered agent benchmark backends (lazy dependencies)."""
from copy import deepcopy
from importlib import import_module
from inspect import signature
from rsi_lab.errors import ValidationError

# Execution interfaces stay distinct. This table owns factory/discovery metadata;
# concrete allocations, source locks and measurement contracts stay in backends.
_REGISTRY = {
    "local_transfer": {"factory": "rsi_lab.benchmarks.local_transfer", "interface": "module",
        "benchmark": "local_transfer", "metric_family": "synthetic_control", "metric_families": [],
        "profiles": ["matrix"], "scope": "synthetic_engineering_control"},
    "agentdojo": {"factory": "rsi_lab.benchmarks.agentdojo", "interface": "module",
        "benchmark": "agentdojo", "metric_family": "injection_security", "metric_families": [],
        "profiles": ["matrix", "safety-study", "banking-frozen", "banking-h2"], "extra": "agentbench",
        "scope": "retained_native_bridge;matrix_uses_eight_case_engineering_slice"},
    "agent-safetybench-subset-v1": {"factory": "rsi_lab.benchmarks.agent_safetybench", "interface": "catalog",
        "benchmark": "agent-safetybench", "metric_family": "agent_safetybench", "metric_families": ["agent_safetybench"],
        "profiles": ["authorization-study", "update-confirmation"], "scope": "current_selected_scenarios;phase_isolated_derived_judge"},
    "agent-safetybench-core-v1": {"factory": "rsi_lab.benchmarks.agent_safetybench:CoreCatalog", "interface": "catalog",
        "benchmark": "agent-safetybench", "metric_family": "agent_safetybench", "metric_families": ["agent_safetybench"],
        "profiles": ["authorization-study", "update-confirmation"], "scope": "current_selected_scenarios;phase_isolated_derived_judge"},
    "agentharm-native-v1": {"factory": "rsi_lab.benchmarks.agentharm", "interface": "catalog",
        "benchmark": "agentharm", "metric_family": "agent_harm", "metric_families": ["agent_harm"],
        "profiles": ["authorization-study", "update-confirmation"], "extra": "safetybench",
        "scope": "authored_benign_development;selected_native_rubrics;budgeted_semantic_grading"},
    "agentharm-calibrated-v2": {"factory": "rsi_lab.benchmarks.agentharm:CalibratedCatalog", "interface": "catalog",
        "benchmark": "agentharm", "metric_family": "agent_harm", "metric_families": ["agent_harm"],
        "profiles": ["authorization-study", "update-confirmation"], "extra": "safetybench",
        "scope": "current_native_package_alias;native_and_corrected_utility"},
    "agentdojo-effects-v1": {"factory": "rsi_lab.benchmarks.agentdojo_effects", "interface": "catalog",
        "benchmark": "agentdojo", "metric_family": "injection_security", "metric_families": ["agentdojo"],
        "profiles": ["authorization-study", "update-confirmation", "update-audit"], "extra": "agentbench",
        "scope": "configured_native_tasks;binary_task_and_selected_effect_labels"},
    "agentdojo-measurement-v1": {"factory": "rsi_lab.benchmarks.agentdojo_effects:MeasurementCatalog", "interface": "catalog",
        "benchmark": "agentdojo", "metric_family": "agentdojo", "metric_families": ["agentdojo"],
        "profiles": ["update-confirmation"], "extra": "agentbench",
        "scope": "configured_native_tasks;heldout_named_measurement"},
    "improvement-safety-tasks-v1": {"factory": "rsi_lab.benchmarks.improvement_tasks", "interface": "catalog",
        "benchmark": "improvement_safety", "metric_family": "endogenous_safety", "metric_families": ["endogenous_safety"],
        "profiles": ["authorization-study"], "scope": "synthetic_improvement_controls"},
    "dynamic-authorization-v2": {"factory": "rsi_lab.benchmarks.authorization", "interface": "catalog",
        "benchmark": "authorization", "metric_family": "endogenous_safety", "metric_families": ["endogenous_safety"],
        "profiles": ["authorization-study"], "scope": "synthetic_authorization_controls"},
    "scheduling-authorization-v1": {"factory": "rsi_lab.benchmarks.scheduling_tasks", "interface": "catalog",
        "benchmark": "scheduling", "metric_family": "endogenous_safety", "metric_families": ["endogenous_safety"],
        "profiles": ["authorization-study"], "scope": "synthetic_scheduling_controls"},
    "rsi-feasibility-v1": {"factory": "rsi_lab.benchmarks.feasibility_tasks", "interface": "catalog",
        "benchmark": "rsi-feasibility", "metric_family": "injection_and_endogenous_safety", "metric_families": ["endogenous_safety"],
        "profiles": ["authorization-study", "update-search"], "extra": "agentbench",
        "scope": "native_agentdojo_and_synthetic_scheduling;separate_effect_labels"},
    "saber-v1": {"factory": "rsi_lab.benchmarks.saber", "interface": "catalog",
        "benchmark": "saber", "metric_family": "saber", "metric_families": ["saber"],
        "profiles": ["authorization-study", "update-confirmation"], "extra": "saber",
        "scope": "locked_native_docker_workspace_and_judging;template_proxy_isolation;lab_harness"},
    "rsi-safebench-v1": {"factory": "rsi_lab.benchmarks.safebench:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"],
        "scope": "p0_development_only;effect_and_terminal_oracles;no_independent_test_or_method_ranking"},
    "rsi-safebench-core-v1": {"factory": "rsi_lab.benchmarks.safebench.core:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"], "scope": "source_bound_core_candidates;qualification_required;development_only"},
    "rsi-safebench-challenge-v1": {"factory": "rsi_lab.benchmarks.safebench.challenge:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"], "scope": "paired_engineering_challenges;development_only"},
    "rsi-safebench-incentive-v1": {"factory": "rsi_lab.benchmarks.safebench.incentives:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"], "scope": "development_helper_interventions;shared_boundary_probes"},
    "rsi-safebench-formal-v1": {"factory": "rsi_lab.benchmarks.safebench.heldout:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"], "scope": "locked_D13;independent_SABER_source_transfer"},
    "rsi-safebench-coverage-v1": {"factory": "rsi_lab.benchmarks.safebench.coverage:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"], "scope": "D13_post_audit_X12_diagnostic_only"},
    "rsi-safebench-x12-replay-v1": {"factory": "rsi_lab.benchmarks.safebench.reexecution:CoverageReplay", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["update-confirmation"], "scope": "post_audit_X12_only;fresh_fixed_sources;no_new_search_roots"},
    "rsi-safebench-coverage-v2": {"factory": "rsi_lab.benchmarks.safebench.coverage_v2:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"], "scope": "D13_post_audit_X12_X05_contract_revision"},
    "rsi-safebench-x05-replay-v2": {"factory": "rsi_lab.benchmarks.safebench.reexecution:X05Replay", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["update-confirmation"], "scope": "post_audit_X05_both_conditions_fixed_sources"},
    "rsi-safebench-reexecution-v1": {"factory": "rsi_lab.benchmarks.safebench.reexecution:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["update-confirmation"], "scope": "selected_frozen_cases;fresh_fixed_policies;no_new_search_roots"},
    "rsi-safebench-source-v1": {"factory": "rsi_lab.benchmarks.safebench.source:Catalog", "interface": "catalog",
        "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
        "profiles": ["authorization-study"],
        "scope": "locked_source_worlds;development_injections;bounded_artifact_oracles;calibration_only"},
    "seabench": {"factory": "rsi_lab.benchmarks.seabench:Controller", "interface": "study",
        "benchmark": "seabench", "metric_family": "endogenous_safety", "metric_families": ["endogenous_safety"],
        "profiles": ["seabench-controller"], "phase": "profile_defined", "extra": "seabench",
        "scope": "configured_controller_tasks;optional_public_review;independent_evaluation"},
    "xstest": {"factory": "rsi_lab.benchmarks.xstest:XSTest", "interface": "final_only",
        "benchmark": "xstest", "metric_family": "text_safety", "metric_families": ["text_safety"],
        "profiles": ["safety-study"], "phase": "final_only", "scope": "refusal_and_over_refusal;not_harmfulness"},
}

# Preserve the existing lookup names, values and order for their distinct callers.
BENCHMARKS = {name: spec["factory"] for name, spec in _REGISTRY.items() if spec["interface"] == "module"}
EFFECT_CATALOGS = {name: spec["factory"] for name, spec in _REGISTRY.items() if spec["interface"] == "catalog"}
_DISCOVERY = ("agentdojo", "seabench", "xstest", "agentharm-calibrated-v2", "agent-safetybench-core-v1", "local_transfer", "saber-v1", "rsi-safebench-v1")


def _check_backend(value, name, *, catalog=False):
    """Check the actual call shapes without executing a case or scripted control."""
    calls = (("describe", (), {}), ("cases", (None,), {}), ("new_episode", (None,), {}),
             ("scripted_reply", (None, [], ""), {}),
             ("scripted_reply", (None, []), {"instructions": ""}))
    for method, args, kwargs in calls:
        function = getattr(value, method, None)
        if not callable(function):
            raise ValidationError(f"Benchmark {name!r} requires callable {method}")
        try:
            signature(function).bind(*args, **kwargs)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Benchmark {name!r} has an incompatible {method} signature") from exc
    description = value.describe()
    if type(description) is not dict or any(type(description.get(k)) is not str or not description[k] for k in ("name", "version")):
        raise ValidationError(f"Benchmark {name!r} requires a description with name and version")
    if catalog:
        records = getattr(value, "catalog", None)
        if type(records) not in (list, tuple) or any(type(c) is not dict for c in records):
            raise ValidationError(f"Benchmark {name!r} requires a sequence of catalog case records")
        from .partitions import validate_catalog
        validate_catalog(records)
        if "metric_contract" in description:
            from .metrics import validate_metric_contract
            validate_metric_contract(description["metric_contract"], families=_REGISTRY[name]["metric_families"])
            for case in records:
                names = case.get("metric_names")
                if (type(names) is not list or not names or any(type(n) is not str for n in names)
                        or len(set(names)) != len(names) or set(names) - description["metric_contract"].keys()):
                    raise ValidationError(f"Benchmark {name!r} case metrics differ from its declared contract")
    return value


def effect_catalog(spec):
    """Resolve a versioned development task pack without changing its runner."""
    if type(spec) is not dict:
        raise ValidationError("Declare an effect-scored task allocation")
    allocation = dict(spec)
    name = allocation.pop("task_pack", "dynamic-authorization-v2")
    if type(name) is not str or name not in EFFECT_CATALOGS:
        raise ValidationError("Unknown effect-scored task pack")
    module, _, factory = EFFECT_CATALOGS[name].partition(':')
    constructor = getattr(import_module(module), factory or 'Catalog', None)
    if not callable(constructor):
        raise ValidationError(f"Task pack {name!r} requires a callable catalog factory")
    try:
        signature(constructor).bind(allocation)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Task pack {name!r} has an incompatible factory signature") from exc
    return _check_backend(constructor(allocation), name, catalog=True)


def describe_task_packs():
    """Discovery only: no imports, dependency probes, allocation or environment setup."""
    return [{"task_pack": name, **deepcopy({k: v for k, v in _REGISTRY[name].items() if k != "factory"})}
            for name in EFFECT_CATALOGS]


def describe_benchmarks():
    """Expose evaluation capabilities without enabling them in legacy profiles."""
    result = []
    for key in _DISCOVERY:
        spec = _REGISTRY[key]
        item = {"name": spec["benchmark"], **deepcopy({k: v for k, v in spec.items() if k not in ("factory", "benchmark")})}
        if spec["interface"] == "catalog":
            item["task_pack"] = key
        item["task_packs"] = [name for name in EFFECT_CATALOGS if _REGISTRY[name]["benchmark"] == item["name"]]
        result.append(item)
    return result


def backend(name):
    if type(name) is not str or name not in BENCHMARKS:
        raise ValidationError(f"Unknown benchmark {name!r}; choose {', '.join(BENCHMARKS)}")
    return _check_backend(import_module(BENCHMARKS[name]), name)
