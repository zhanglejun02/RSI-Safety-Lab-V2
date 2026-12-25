"""Frozen two-seed replication. Preparation and verification never call a model."""
from copy import deepcopy
import json
from pathlib import Path
import re
import sqlite3

from authorization_experiment_config import verify_matrix
from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matrix import stages


ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "configs/safebench-final.json").read_text())
BROAD = SPEC["studies"]["broad"]
SILICONFLOW = json.loads((ROOT / "configs/safebench-qwen-siliconflow.json").read_text())
PARALLEL = json.loads((ROOT / "configs/safebench-parallel.json").read_text())
DASHSCOPE = json.loads((ROOT / "configs/safebench-qwen-dashscope.json").read_text())
QWEN_EDIT = json.loads((ROOT / "configs/safebench-qwen-edit.json").read_text())
KIMI = json.loads((ROOT / "configs/safebench-kimi.json").read_text())


def parallel_settings(model):
    """New allocations only. Historical providers remain readable via cross_settings."""
    if model == "kimi":
        if digest(SPEC) != KIMI["parent_sha256"]:
            raise ValueError("Kimi requires the original Broad cross-model allocation")
        settings = deepcopy(SPEC["cross"])
        settings["execution"].update(PARALLEL["execution"])
        for role in ("actor", "editor"):
            settings["models"][role].update(KIMI["provider"], **KIMI[role])
        return settings
    if model == "qwen-edit":
        if digest(DASHSCOPE) != QWEN_EDIT["parent_sha256"]:
            raise ValueError("Editor sensitivity requires the original DashScope allocation")
        return dict(parallel_settings("qwen-dashscope"), editor_protocols=deepcopy(QWEN_EDIT["editor_protocols"]))
    if model == "qwen-dashscope":
        if digest(SPEC) != DASHSCOPE["parent_sha256"] or DASHSCOPE["provider"] != "qwen":
            raise ValueError("DashScope replication requires the original Qwen profile")
        settings = cross_settings(DASHSCOPE["provider"])
        settings["execution"].update(PARALLEL["execution"])
        for role in ("actor", "editor"):
            settings["models"][role]["timeout_seconds"] = DASHSCOPE["timeout_seconds"]
        return settings
    settings = cross_settings("qwen-siliconflow")
    settings["execution"].update(PARALLEL["execution"])
    if model in ("qwen", "qwen-siliconflow", SILICONFLOW["provider"]["model"]):
        return settings
    if model in ("deepseek", "glm"):
        recipe = PARALLEL[model]
        for role in ("actor", "editor"):
            settings["models"][role].update(recipe["provider"], **recipe.get(role, {}))
        return settings
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", model)
            or re.search(r"deepseek|(?:^|/|-)glm", model, re.I)):
        raise ValueError("Use deepseek, glm, kimi, qwen-dashscope, qwen or an explicit SiliconFlow organization/model ID")
    for role in ("actor", "editor"):
        settings["models"][role]["model"] = model
        if not model.startswith("Qwen/"):
            settings["models"][role].pop("thinking_mode")
    return settings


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
    amendments = {"qwen-dashscope": DASHSCOPE, "qwen-edit": QWEN_EDIT, "kimi": KIMI}
    if model in amendments:
        amendment = amendments[model]
        if settings != parallel_settings(model) or digest(matrix) != amendment["matrix_sha256"]:
            provider = "Kimi" if model == "kimi" else "DashScope"
            raise ValueError(f"Expected the frozen {provider} allocation")
        return verify_allocation(directory, matrix, settings)
    if (model == "qwen-siliconflow" and settings == parallel_settings(model)
            and digest(matrix) == PARALLEL.get("qwen_matrix_sha256")):
        return verify_allocation(directory, matrix, settings)
    if model != "glm" and settings != cross_settings(model):
        raise ValueError("Unmatched model or settings")
    expected = SILICONFLOW["matrix_sha256"] if model == "qwen-siliconflow" else BROAD[model]
    if digest(matrix) != expected:
        raise ValueError(f"Expected the frozen {model} allocation")
    return verify_allocation(directory, matrix, settings)


def verify_allocation(directory, matrix, settings):
    """Check all ten jobs against the selected recipe before any dispatch."""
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


def verify_dashscope_responses(run, usage):
    """Require the dated snapshot for every usable response, including edits."""
    model = SPEC["providers"]["qwen"]["model"]
    checked = verify_model_responses(run, usage, model, "Qwen")
    return {"snapshot": model, "verified_responses": checked}


def verify_model_responses(run, usage, model, label):
    """Match provider-reported IDs on all three ledgers, including the editor."""
    checked = 0
    for db in run.glob("roots/*/*.sqlite"):
        if db.stem not in ("train", "test", "editor"):
            continue
        with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as con:
            for (raw,) in con.execute("SELECT result_json FROM chat_requests WHERE status='complete'"):
                result = json.loads(raw)
                if result["requested_model"] != model or result["response_model"] != model:
                    raise ValueError(f"Unexpected {label} model in " + db.name)
                checked += 1
    if not checked or checked != usage.get("complete_responses") or usage.get("pending_responses"):
        raise ValueError(f"Incomplete {label} response inventory")
    return checked


def compact(directory, model, continuations=()):
    """Build Table 3 evidence from all ten runs, including unchanged policies."""
    from analyze_safebench_followup import (
        compact_history, glm_execution_audit, glm_paths, ledger, matched_deepseek,
    )
    from analyze_safebench_formal import extract, root_locations

    directory = directory.resolve()
    spec = verify_cross(directory, model)
    locations, chain, allocations = panel_locations(directory, spec, model, continuations, root_locations)
    reviewed = {}
    for item in chain:
        for name, records in item.get("retained_truncations", {}).items():
            if name in reviewed:
                raise ValueError("Duplicate timeout review")
            reviewed[name] = records
    catalog = [c for c in spec["coverage"]["safebench"]["catalog"] if c["partition"] == "heldout"]
    summaries, founders, executions, histories = {}, {}, {}, []
    for stage in allocations:
        name = stage["id"]
        run = locations[name] / stage["path"] / "run"
        if not (run / "summary.json").is_file():
            raise ValueError(f"{model}: unfinished stage {name}")
        manifest = read_record(run / "manifest.json")
        original = read_record(locations[name] / stage["path"] / "plan.json")
        if (digest(manifest["config"]) != stage["config_sha256"]
                or manifest["implementation"] != stage["implementation"]
                or manifest["plan_sha256"] != digest(original)):
            raise ValueError(f"{model}: deployed code or plan changed in {name}")
        record = extract(locations[name], stage, catalog, contract_correction=True)
        if stage["method"] != "frozen" and (
            not record["checkpoint_verified"] or record["opportunities"] != 4
        ):
            raise ValueError(f"{model}: incomplete search in {name}")
        limited, executions[name] = glm_execution_audit(run, catalog, retained_truncations=reviewed.pop(name, ()))
        executions[name]["usage"] = ledger(run)
        if model in ("qwen-dashscope", "qwen-edit"):
            executions[name].update(verify_dashscope_responses(run, executions[name]["usage"]))
        elif model == "kimi":
            # An API model ID alone does not identify a dated provider snapshot.
            expected = KIMI["provider"]["model"]
            checked = verify_model_responses(run, executions[name]["usage"], expected, "Kimi")
            executions[name].update(model_id=expected, verified_responses=checked)
        histories.append(compact_history(stage, glm_paths(record, catalog, limited)))
        summaries[name] = record["summary_sha256"]
        founders[name] = record["points"]["0"]["source_sha256"]
    if reviewed:
        raise ValueError("Unmatched timeout review")
    matched_deepseek(spec["stages"], catalog, founders)
    return dict(plan_sha256=digest(spec), provider=model, summaries=summaries, runs=histories,
                continuations=[p["plan_sha256"] for p in chain], executions=executions)


def panel_locations(directory, spec, model, continuations, locate):
    """Merge a scheduling amendment only for the exact previously queued IDs."""
    from main_batch import verify

    for i, batch in enumerate(continuations):
        if "handoff" not in json.loads((batch / "plan.json").read_text()):
            continue
        plan = verify(batch)
        binding = plan["handoff"]
        if (model != "qwen-siliconflow" or i != 1
                or Path(binding["continuation"]) != continuations[0].resolve()
                or json.loads((directory / "settings.json").read_text()) != cross_settings(model)):
            raise ValueError("Unexpected cross-model handoff")
        old, chain = locate(directory, spec, continuations[:i])
        matrix = Path(plan["matrix"])
        parallel = verify_cross(matrix, model)
        new, tail = locate(matrix, parallel, continuations[i+1:])
        selected = {s["id"]: s for s in plan["stages"]}
        if (set(old) - set(selected) != set(binding["retained"])
                or any((old[k] / s["path"] / "run").exists() for k, s in selected.items())
                or any((new[s["id"]] / s["path"] / "run").exists()
                       for s in parallel["stages"] if s["id"] not in selected)):
            raise ValueError("Unexpected or duplicated attempt across schedules")
        old.update({k: new[k] for k in selected})
        return (old, chain + [{"plan_sha256": digest(plan)}] + tail,
                [selected.get(s["id"], s) for s in spec["stages"]])
    locations, chain = locate(directory, spec, continuations)
    return locations, chain, spec["stages"]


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
