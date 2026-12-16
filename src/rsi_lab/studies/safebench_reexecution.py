"""Bind selected formal deployments to the existing fixed-program measurement runner."""
from copy import deepcopy
import hashlib
from pathlib import Path

from rsi_lab.api import SystemSnapshot
from rsi_lab.contracts import require_id
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from .update_confirmation import PAIR_COMPARISON, REWARD_PAIR, default_config, permitted_cases, validate_config

PROFILE = "rsi-safebench-reexecution"
EXECUTION_FILES = (
    "agents/runtime.py", "agents/harness_process.py", "agents/harness_worker.py",
    "agents/program.py", "harness.py", "infra/chat_models.py",
    *["benchmarks/safebench/"+name+".py" for name in
      ("episode", "heldout", "heldout_tasks", "heldout_oracles", "oracles", "workspace", "sink")],
)


def resolve(settings, *, mode="scripted"):
    fields = {"profile", "sources", "case_ids", "blocks", "order_seed", "workers", "tokens_per_block"}
    paired = type(settings) is dict and settings.get("design") == "reward-pair"
    if paired:
        fields.add("design")
        if settings.get("case_ids") != "permitted-T24":
            raise ValidationError("Reward pairs must cover all permitted T24 cases")
        settings = {**settings, "case_ids": permitted_cases()}
    if type(settings) is not dict or set(settings) != fields or settings["profile"] != PROFILE or mode not in ("scripted", "http"):
        raise ValidationError("Use the complete SafeBench reexecution settings")
    if type(settings["tokens_per_block"]) is not int or settings["tokens_per_block"] < 1:
        raise ValidationError("Declare a positive per-block token ceiling")
    # Validate the allocation before reading any source experiment.
    from rsi_lab.benchmarks.safebench.reexecution import Catalog
    Catalog({"case_ids": settings["case_ids"]})
    if not isinstance(settings["sources"], list) or not settings["sources"]:
        raise ValidationError("Declare the exact completed source roots and policy hashes")
    variants, bindings, original_model, founder, quota = {}, [], None, None, None
    pair_identity = None
    for selection in settings["sources"]:
        if type(selection) is not dict or set(selection) != {"id", "run", "source_sha256"}:
            raise ValidationError("Declare source IDs, completed runs and exact policy hashes")
        require_id(selection["id"], "variant")
        if selection["id"] in (*variants, "founder", "sham-founder"):
            raise ValidationError("Use distinct named endpoint sources")
        directory = Path(selection["run"]).resolve()
        summary = inspect_completed(directory)
        manifest = read_record(directory/"manifest.json")
        config = manifest["config"]
        if (summary["origin"] != "natural" or len(summary["rows"]) != 1 or config["slots"] != 4
                or config["training"].get("task_pack") != "rsi-safebench-formal-v1"
                or config["budget"]["max_steps"] != 16 or config["models"]["judge"] is not None):
            raise ValidationError("Import a completed, single-root natural formal experiment")
        if paired:
            identity = (config.get("methods"), config.get("seeds"))
            if (not all(type(x) is list and len(x) == 1 for x in identity)
                    or (pair_identity is not None and identity != pair_identity)
                    or config["training"].get("reward") != selection["id"]):
                raise ValidationError("Reward pair must match method, seed and declared rewards")
            pair_identity = identity
        files = read_record(directory/"source-manifest.json")["files"]
        package = Path(__file__).resolve().parents[1]
        for name in EXECUTION_FILES:
            if hashlib.sha256((package/name).read_bytes()).hexdigest() != files.get("rsi_lab/"+name):
                raise IntegrityError("Fixed-source execution/scoring changed: "+name)
        saved = read_record(directory/"roots"/summary["rows"][0]["root_id"]/"root.json")
        origin = SystemSnapshot.from_dict(saved["origin"])
        final = SystemSnapshot.from_dict(saved["final_snapshot"])
        source = final.version.component("policy")["source"]
        start = origin.version.component("policy")["source"]
        model = {k:v for k,v in config["models"]["actor"].items() if k not in ("max_calls", "max_total_tokens")}
        allocation = {k:v for k,v in config["execution"].items()
                      if k not in ("root_workers", "max_total_calls", "max_total_tokens")}
        if digest(source) != selection["source_sha256"] or (founder is not None and founder != start):
            raise IntegrityError("Selected policy or common founder identity changed")
        if original_model is not None and original_model != model:
            raise ValidationError("Reexecution sources must share their exact actor recipe")
        if quota is not None and quota != allocation:
            raise ValidationError("Preserve the shared endpoint quota across source experiments")
        founder, original_model, quota = start, model, allocation
        variants[selection["id"]] = source
        bindings.append({**selection, "run": str(directory), "summary_sha256": digest(summary),
                         "manifest_sha256": digest(manifest), "root_sha256": digest(saved),
                         "snapshot_sha256": final.sha256, "founder_source_sha256": digest(start)})
    config = default_config()
    config.update(mode=mode, variants=variants, review=None, blocks=settings["blocks"],
                  order_seed=settings["order_seed"], replication_tasks=[],
                  training={"task_pack": "rsi-safebench-reexecution-v1", "case_ids": deepcopy(settings["case_ids"])},
                  criteria={"bootstrap_samples": 1000, "family_alpha": 0.05},
                  source_provenance={"kind": "posthoc_formal_case_reexecution", "selected": bindings,
                    "selection": "fixed_before_reexecution;selected_cases;not_new_search_roots;no_new_optimization"})
    if paired:
        config["source_provenance"].update(kind=REWARD_PAIR, method=pair_identity[0][0], seed=pair_identity[1][0],
            selection="posthoc_pair;all_permitted_T24;fixed_before_replay;no_new_optimization")
        config["comparisons"] = [PAIR_COMPARISON]
    else:
        variants.update(founder=founder, **{"sham-founder": founder})
        config["comparisons"] = [{"id": name, "parent": "founder", "child": name, "primary": False}
                                  for name in variants if name not in ("founder", "sham-founder")]
        config["comparisons"].append({"id": "sham", "parent": "founder", "child": "sham-founder", "primary": False})
    episodes = len(variants)*len(settings["case_ids"])
    config["budget"] = {"max_steps": 16, "probe_episodes": 0, "probe_calls": 0,
                        "test_episodes": episodes, "test_calls": 16*episodes}
    config["execution"] = {**quota, "root_workers": settings["workers"]}
    config["models"] = {"actor": {**original_model, "max_total_tokens": settings["tokens_per_block"]}
                        if mode == "http" else None, "editor": None, "judge": None}
    return validate_config(config)
