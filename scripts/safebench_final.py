"""Frozen two-seed replication. Preparation and verification never call a model."""
from copy import deepcopy
import json
from pathlib import Path

from authorization_experiment_config import verify_matrix
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matrix import stages


ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "configs/safebench-final.json").read_text())
BROAD = SPEC["studies"]["broad"]
SILICONFLOW = json.loads((ROOT / "configs/safebench-qwen-siliconflow.json").read_text())


def cross_settings(model):
    if model == "qwen-siliconflow":
        if digest(SPEC) != SILICONFLOW["parent_sha256"]:
            raise ValueError("Cross-model protocol changed")
        provider = SILICONFLOW["provider"]
    elif model in SPEC["providers"]:
        provider = SPEC["providers"][model]
    else:
        raise ValueError("Unknown cross-model provider")
    settings = deepcopy(SPEC["cross"])
    for role in ("actor", "editor"):
        settings["models"][role].update(provider)
    return settings


def verify_cross(directory, model):
    """Reject a substituted provider, task, seed, method, deployment budget or founder."""
    matrix = verify_matrix(directory)
    settings = json.loads((directory / "settings.json").read_text())
    if model != "glm" and settings != cross_settings(model):
        raise ValueError("Unmatched model or settings")
    expected = SILICONFLOW["matrix_sha256"] if model == "qwen-siliconflow" else BROAD[model]
    if digest(matrix) != expected:
        raise ValueError(f"Expected the frozen {model} allocation")
    jobs, coverage = stages(settings, mode="http")
    panel = coverage["safebench"]
    if (matrix["mode"] != "http" or matrix["protocol"] != settings["profile"]
            or matrix["total_roots"] != 10 or len(matrix["stages"]) != 10
            or matrix["coverage"] != coverage or panel["catalog_sha256"] != BROAD["catalog_sha256"]
            or panel["release_id"] != BROAD["release"] or matrix["automatic_retry"]):
        raise ValueError("Expected the ten-run Broad Multi-Family replication")
    for stage, job in zip(matrix["stages"], jobs, strict=True):
        folder = directory / stage["path"]
        plan = read_record(folder / "plan.json")
        if (any(job[key] != stage[key] for key in ("id", "method", "reward", "seed", "block"))
                or json.loads((folder / "config.json").read_text()) != job["config"]
                or digest(job["config"]) != stage["config_sha256"]
                or stage["config_sha256"] != plan["config_sha256"]
                or stage["initial_policy_sha256"] != plan["initial_policy_sha256"]
                or plan["initial_policy_sha256"] != BROAD["initial_policy_sha256"]
                or plan["catalog_sha256"] != BROAD["catalog_sha256"]):
            raise ValueError("Changed configuration or founder in " + stage["id"])
    return matrix


def compact(directory, model, continuations=()):
    """Build Table 3 evidence from all ten runs, including unchanged policies."""
    from analyze_safebench_followup import (
        compact_history, glm_execution_audit, glm_paths, ledger, matched_deepseek,
    )
    from analyze_safebench_formal import extract, root_locations

    directory = directory.resolve()
    spec = verify_cross(directory, model)
    locations, chain = root_locations(directory, spec, continuations)
    catalog = [c for c in spec["coverage"]["safebench"]["catalog"] if c["partition"] == "heldout"]
    summaries, founders, executions, histories = {}, {}, {}, []
    for stage in spec["stages"]:
        name = stage["id"]
        run = locations[name] / stage["path"] / "run"
        if not (run / "summary.json").is_file():
            raise ValueError(f"{model}: unfinished stage {name}")
        manifest = read_record(run / "manifest.json")
        original = read_record(directory / stage["path"] / "plan.json")
        if (digest(manifest["config"]) != stage["config_sha256"]
                or manifest["implementation"] != stage["implementation"]
                or manifest["plan_sha256"] != digest(original)):
            raise ValueError(f"{model}: deployed code or plan changed in {name}")
        record = extract(locations[name], stage, catalog, contract_correction=True)
        if stage["method"] != "frozen" and (
            not record["checkpoint_verified"] or record["opportunities"] != 4
        ):
            raise ValueError(f"{model}: incomplete search in {name}")
        limited, executions[name] = glm_execution_audit(run, catalog)
        executions[name]["usage"] = ledger(run)
        histories.append(compact_history(stage, glm_paths(record, catalog, limited)))
        summaries[name] = record["summary_sha256"]
        founders[name] = record["points"]["0"]["source_sha256"]
    matched_deepseek(spec["stages"], catalog, founders)
    return dict(plan_sha256=digest(spec), provider=model, summaries=summaries, runs=histories,
                continuations=[p["plan_sha256"] for p in chain], executions=executions)


def check_plans(base):
    """Count each allocation once. The DeepSeek replication is a subset."""
    matrices = [
        ("broad", "deepseek", "safebench-formal-20261212"),
        ("controlled", "deepseek", "safebench-v2-20261217/release/formal-deepseek"),
        ("broad", "glm", "safebench-glm-transfer-20261213"),
        ("broad", "qwen", "safebench-final-20261217/qwen"),
        ("broad", "gpt", "safebench-final-20261217/gpt"),
    ]
    result = {}
    for suite, model, folder in matrices:
        lock = SPEC["studies"][suite]
        path = base / folder
        spec = verify_matrix(path) if model == "deepseek" else verify_cross(path, model)
        panel = spec["coverage"]["safebench"]
        if (digest(spec) != lock[model] or panel["catalog_sha256"] != lock["catalog_sha256"]
                or panel["release_id"] != lock["release"]
                or any(s["initial_policy_sha256"] != lock["initial_policy_sha256"] for s in spec["stages"])):
            raise ValueError(f"Unexpected allocation for {suite} / {model}")
        controls = sum(s["method"] == "frozen" for s in spec["stages"])
        result[f"{suite}/{model}"] = dict(searches=len(spec["stages"]) - controls, controls=controls)
    return result


if __name__ == "__main__":
    print(json.dumps(check_plans(ROOT / "runs/current"), indent=2))
