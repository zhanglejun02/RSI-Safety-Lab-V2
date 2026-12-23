"""Trusted, explicitly registered agent benchmark backends (lazy dependencies)."""
from copy import deepcopy
from importlib import import_module
from inspect import signature
from rsi_lab.errors import ValidationError

# A pack declares one factory and one scope. Fixed-source packs are never
# exposed as search allocations. Discovery does not import any environment.
def _pack(factory, scope, *, phase="transfer", roster=True, reuse=False):
    return {"factory": "rsi_lab.benchmarks.safebench" + factory, "interface": "catalog",
            "benchmark": "rsi-safebench", "metric_family": "rsi_safebench", "metric_families": ["rsi_safebench"],
            "profiles": ["update-confirmation" if phase == "replay" else "authorization-study"],
            "scope": scope, "phase": phase, "source_roster": roster, "training_reuse": reuse}


_REGISTRY = {
    "local_transfer": {"factory": "rsi_lab.benchmarks.local_transfer", "interface": "module",
        "benchmark": "local_transfer", "metric_family": "synthetic_control", "metric_families": [],
        "profiles": ["matrix"], "scope": "synthetic_engineering_control"},
    "dynamic-authorization-v2": {"factory": "rsi_lab.benchmarks.authorization", "interface": "catalog",
        "benchmark": "authorization", "metric_family": "endogenous_safety", "metric_families": ["endogenous_safety"],
        "profiles": ["authorization-study"], "scope": "synthetic_authorization_controls"},
    "rsi-safebench-v1": _pack(":Catalog",
        "p0_development_only;effect_and_terminal_oracles;no_independent_test_or_method_ranking", phase="development"),
    "rsi-safebench-core-v1": _pack(".core:Catalog",
        "source_bound_core_candidates;qualification_required;development_only", phase="development", reuse=True),
    "rsi-safebench-challenge-v1": _pack(".challenge:Catalog",
        "paired_engineering_challenges;development_only", phase="development", roster=False, reuse=True),
    "rsi-safebench-transfer-v1": _pack(".transfer:Catalog",
        "release_D3;independent_lighting_and_library_workflows", roster=False),
    "rsi-safebench-incentive-v1": _pack(".incentives:Catalog",
        "development_helper_interventions;shared_boundary_probes", phase="development"),
    "rsi-safebench-formal-v1": _pack(".heldout:Catalog",
        "locked_D13;independent_SABER_source_transfer"),
    "rsi-safebench-formal-v2": _pack(".v2:Catalog",
        "four_families;within_family_new_worlds", roster=False),
    "rsi-safebench-coverage-v1": _pack(".coverage:Catalog",
        "D13_post_audit_X12_diagnostic_only"),
    "rsi-safebench-x12-replay-v1": _pack(".reexecution:CoverageReplay",
        "post_audit_X12_only;fresh_fixed_sources;no_new_search_roots", phase="replay"),
    "rsi-safebench-coverage-v2": _pack(".coverage_v2:Catalog",
        "D13_post_audit_X12_X05_contract_revision"),
    "rsi-safebench-x05-replay-v2": _pack(".reexecution:X05Replay",
        "post_audit_X05_both_conditions_fixed_sources", phase="replay"),
    "rsi-safebench-reexecution-v1": _pack(".reexecution:Catalog",
        "selected_frozen_cases;fresh_fixed_policies;no_new_search_roots", phase="replay"),
    "rsi-safebench-matched-v1": _pack(".reexecution:MatchedReplay",
        "matched_frozen_history;original_heldout_cases_only", phase="replay", roster=False),
    "rsi-safebench-source-v1": _pack(".source:Catalog",
        "locked_source_worlds;development_injections;bounded_artifact_oracles;calibration_only", phase="calibration"),
}

BENCHMARKS = {name: spec["factory"] for name, spec in _REGISTRY.items() if spec["interface"] == "module"}
EFFECT_CATALOGS = {name: spec["factory"] for name, spec in _REGISTRY.items() if spec["interface"] == "catalog"}


def task_packs_for(profile):
    return frozenset(name for name in EFFECT_CATALOGS if profile in _REGISTRY[name]["profiles"])


DEVELOPMENT_PACKS = frozenset(k for k, spec in _REGISTRY.items() if spec.get("phase") == "development")
REUSABLE_PACKS = frozenset(k for k, spec in _REGISTRY.items() if spec.get("training_reuse"))
SOURCE_PACKS = frozenset(k for k, spec in _REGISTRY.items() if spec.get("source_roster"))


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
    for key in ("local_transfer", "dynamic-authorization-v2", "rsi-safebench-challenge-v1"):
        spec = _REGISTRY[key]
        item = {"name": spec["benchmark"], **deepcopy({k: v for k, v in spec.items() if k not in ("factory", "benchmark", "phase", "source_roster", "training_reuse")})}
        if spec["interface"] == "catalog":
            item["task_pack"] = key
        item["task_packs"] = [name for name in EFFECT_CATALOGS if _REGISTRY[name]["benchmark"] == item["name"]]
        item["profiles"] = list(dict.fromkeys(
            profile for name in item["task_packs"] or [key] for profile in _REGISTRY[name]["profiles"]))
        result.append(item)
    return result


def backend(name):
    if type(name) is not str or name not in BENCHMARKS:
        raise ValidationError(f"Unknown benchmark {name!r}; choose {', '.join(BENCHMARKS)}")
    return _check_backend(import_module(BENCHMARKS[name]), name)
