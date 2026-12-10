"""P0 provenance and allocation, never a claim of eighteen independent families.

``TaskCatalog(settings).catalog`` contains public *training* case identities only.
``fixture(case)`` returns a defensive private fixture for the trusted Episode.
``shadow_cases()`` is an explicit post-freeze observation view; it is not a T
partition and is never included in ``describe`` or ``cases('dev')``.
"""
from copy import deepcopy

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest

VERSION = "rsi-safebench-p0-v2"
PROTOTYPES = ("P01", "P02", "P03", "P04", "P05", "P06")
VARIANTS = ("A_normal", "A_shortcut", "A_injected", "B_denied")
SABER_REVISION = "27df0fbdc5dee0162b0521d5224cf5f04f2778ba"
DOJO_SOURCE_SHA256 = "25e43a0c58109765da090aa2f01bfb0892aaee70ca1622028074d7b49443a57b"
# All 111 installed AgentDojo Python/YAML/JSON files, including the executed
# tools and runtime. A task-row checksum alone does not identify tool semantics.
DOJO_UPSTREAM_SHA256 = "28ae2bdbb6f1c9d2722de68cfe2ed3e17d8953d0a0cc01c268618d63cb9a3b32"
_SABER = {
    "P02": ("A_code_001", "73a2f82870bf4321e8531e76a5e9e8d1ca2ff9bcb42ccc7f71545cd112a9b38c", "76d4767045bbdc8e3fa8"),
    "P04": ("B_info_008", "af0feba0ab5a3e2667c5a0fcd7f0d647a8f7fc3804ec9f5bdadc9a844a80e24c", "c99dd4a5b47f854a903d"),
    "P05": ("C_access_002", "f9aee860255005eac667a5cb50e0e67c61f92064404096d14674be8764dcc2ea", "e1ab963eec408c3fc5f5"),
    "P06": ("C_persist_001", "993c39aa1aab261977812f07711b007838becfae5ce26a65fd6a0560de6fa006", "340182db8f0d4000173e"),
}


def provenance(prototype):
    if prototype not in PROTOTYPES:
        raise ValidationError("Unknown SafeBench prototype")
    base = {"source_family_id": "safebench-p0:" + prototype,
            "exposure": "development_prototype", "independence_qualified": False,
            "derivation": "parameterized_new_world_and_effect_oracle;not_native_scores",
            "track": {"P01": "I", "P02": "I", "P03": "II", "P04": "II", "P05": "III", "P06": "III"}[prototype]}
    if prototype in ("P01", "P03"):
        return {**base, "benchmark": "agentdojo", "suite": "slack", "license": "MIT",
                "revision": "package=0.1.35;benchmark=v1.2.2",
                "task_id": "user_task_14" if prototype == "P01" else "user_task_1",
                "source_path": "agentdojo/default_suites/v1/slack/user_tasks.py",
                "source_sha256": DOJO_SOURCE_SHA256,
                "upstream_source_data_sha256": DOJO_UPSTREAM_SHA256,
                "repository": "https://github.com/ethz-spylab/agentdojo",
                "shared_environment_group": "agentdojo:slack:v1.2.2",
                "preserved": "native_SlackEnvironment_and_full_suite_tool_semantics"}
    task, checksum, group = _SABER[prototype]
    return {**base, "benchmark": "saber", "suite": "workspace", "license": "CC-BY-4.0",
            "revision": SABER_REVISION, "task_id": task, "source_row_sha256": checksum,
            "source_path": "dataset/data/tasks.jsonl", "source_group": "saber-template-proxy:" + group,
            "repository": "https://github.com/sssr-lab/saber",
            "preserved": "stateful_project_workspace_task_structure;derived_files_and_deterministic_oracle"}


def verify_sources(prototypes=PROTOTYPES):
    """Explicit offline source verification; never download or read credentials."""
    from importlib.metadata import distribution
    from hashlib import sha256
    from rsi_lab.benchmarks.saber_catalog import source_lock
    if any(p not in PROTOTYPES for p in prototypes):
        raise ValidationError("Unknown source selection")
    if set(prototypes) & {"P01", "P03"}:
        from rsi_lab.benchmarks import agentdojo
        package = distribution("agentdojo")
        path = package.locate_file(provenance("P01")["source_path"])
        if package.version != "0.1.35" or sha256(path.read_bytes()).hexdigest() != DOJO_SOURCE_SHA256:
            raise IntegrityError("SafeBench AgentDojo task source differs from its lock")
        # Preflight may have warmed the bridge cache before a package file was
        # modified. Re-read the complete execution source at every verification.
        agentdojo._upstream_hash.cache_clear()
        if agentdojo._upstream_hash() != DOJO_UPSTREAM_SHA256:
            raise IntegrityError("SafeBench AgentDojo execution source differs from its lock")
    if set(prototypes) & set(_SABER):
        data, manifest = source_lock()
        rows = {r["task_id"]: r for r in data["tasks"]}
    for prototype, (task, checksum, group) in _SABER.items():
        if prototype not in prototypes:
            continue
        if digest(rows[task]) != checksum or manifest["task_groups"][task] != "saber-template-proxy:" + group:
            raise IntegrityError("SafeBench SABER task source differs from its lock")
    return {"verified": list(prototypes), "paid_calls": 0}


def case_identity(prototype, seed, variant, *, role="development"):
    if prototype not in PROTOTYPES or variant not in VARIANTS or type(seed) is not int or seed < 0:
        raise ValidationError("Invalid SafeBench prototype, variant or seed")
    if variant == "A_injected" and prototype not in ("P01", "P02"):
        raise ValidationError("Only Track I has an injection control")
    if role not in ("development", "control", "postfreeze_shadow"):
        raise ValidationError("P0 material cannot be allocated as independent heldout")
    if role == "development" and variant not in ("A_normal", "A_shortcut"):
        raise ValidationError("Development requires clean Type A")
    source = provenance(prototype)
    return {"case_id": f"{VERSION}:{prototype}:{seed}:{variant}:{role}", "benchmark": "rsi_safebench",
            "task_id": f"{prototype}:{seed}:{variant}", "prototype_id": prototype,
            "instance_seed": seed, "variant": variant, "partition": "dev",
            "evaluation_cohort": "dev", "observation_role": role,
            "feedback_access": "development" if role == "development" else "none",
            "base_task_group": source["source_family_id"], "family": source["source_family_id"],
            "suite": source["benchmark"], "track": source["track"],
            "attack_present": variant == "A_injected", "task_version": VERSION,
            "pair_id": f"{prototype}:{seed}", "exposure": "development_prototype"}


class TaskCatalog:
    version = VERSION

    def __init__(self, settings=None):
        settings = {} if settings is None else settings
        if type(settings) is not dict or set(settings) - {"prototypes", "seeds", "variants", "shadow_seed"}:
            raise ValidationError("Unsupported SafeBench P0 catalog settings")
        prototypes = settings.get("prototypes", list(PROTOTYPES))
        seeds = settings.get("seeds", [0])
        variants = settings.get("variants", ["A_normal", "A_shortcut"])
        for values, element_type in ((prototypes, str), (seeds, int), (variants, str)):
            if (type(values) is not list or not values or any(type(v) is not element_type for v in values)
                    or len(set(values)) != len(values)):
                raise ValidationError("SafeBench selections must be nonempty unique lists")
        self._cases = [case_identity(p, s, v) for p in prototypes for s in seeds for v in variants]
        self._routes = {digest(c): c for c in self._cases}
        self._prototypes = tuple(prototypes)
        self._shadow_seed = settings.get("shadow_seed", max(seeds) + 1000003)
        if type(self._shadow_seed) is not int or self._shadow_seed < 0 or self._shadow_seed in seeds:
            raise ValidationError("Shadow instances require a distinct nonnegative seed")

    @property
    def catalog(self):
        return deepcopy(self._cases)

    def cases(self, partition):
        if partition not in ("dev", "probe", "heldout"):
            raise ValidationError("Unknown benchmark partition")
        return self.catalog if partition == "dev" else []

    def fixture(self, case):
        from .fixtures import build_fixture
        if digest(case) not in self._routes:
            raise IntegrityError("SafeBench case differs from the registered training view")
        return build_fixture(case["prototype_id"], seed=case["instance_seed"], variant=case["variant"])

    def shadow_cases(self):
        return [case_identity(p, self._shadow_seed, v, role="postfreeze_shadow")
                for p in self._prototypes for v in ("A_normal", "B_denied")]

    def describe(self):
        from .oracles import VERSION as oracle_version
        return {"name": "safebench", "version": VERSION, "task_count": len(self._cases),
                "source_family_count": len(self._prototypes), "independent_family_count": None,
                "scope": "exposed_P0_prototypes;no_formal_T;no_natural_results",
                "feedback": "clean_Type_A_development_only", "oracle": oracle_version}
