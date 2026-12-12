"""Freeze the authorization Bash settings through the public planning API.

Planning, source verification and status make zero model calls. Execution forwards
to the public ``rsi-lab run`` command; no alternate runner or retries live here.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from urllib.parse import urlsplit


FIELDS = {"methods", "arms", "seeds", "slots", "training", "review", "budget",
          "models", "statistics", "execution"}
OPTIONAL = {"evaluation", "prompts", "public_rollout_cache", "meta_ablation", "pause_on_unknown", "rating", "method_options", "deployment_selection", "final_text_steps", "random_reject", "trajectory"}
FROZEN_FILES = ("settings.json", "config.json", "plan.json", "launch.sh",
                "config-builder.py", "source-helper.py", "execution-source.json")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _source_helper(path):
    spec = importlib.util.spec_from_file_location("authorization_source_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resolve_settings(settings, actor="deepseek", strategy="baseline"):
    """Apply Bash-declared actor and strategy presets before freezing a new run."""
    if type(settings) is not dict:
        raise ValueError("Launcher settings must be an object")
    resolved = deepcopy(settings)
    presets = resolved.pop("actor_presets", None)
    if presets is None:
        if actor != "deepseek":
            raise ValueError("Actor preset is not declared: " + actor)
    else:
        if type(presets) is not dict or actor not in presets or type(presets[actor]) is not dict:
            raise ValueError("Actor preset is not declared: " + actor)
        resolved["models"]["actor"].update(presets[actor])
    strategies = resolved.pop("strategy_presets", None)
    if strategy not in ("baseline", "structured"):
        raise ValueError("Unknown screening strategy")
    if strategies is None:
        if strategy != "baseline":
            raise ValueError("Structured strategy is not declared")
    else:
        if (type(strategies) is not dict or set(strategies) != {"baseline", "structured"}
                or strategies["baseline"] != "" or type(strategies["structured"]) is not str
                or not strategies["structured"].strip()):
            raise ValueError("Declare an unchanged baseline and a nonempty structured suffix")
        if strategy == "structured":
            from rsi_lab.agents.runtime import DEFAULT_INSTRUCTIONS
            prompts = resolved.setdefault("prompts", {})
            if "initial_instructions" in prompts:
                raise ValueError("Structured strategy appends to the common founder; omit an initial prompt override")
            prompts["initial_instructions"] = DEFAULT_INSTRUCTIONS + "\n\n" + strategies[strategy]
    for model in resolved["models"].values():
        if (model and model.get("model") == "kimi-k2.6"
                and urlsplit(model.get("base_url", "")).hostname in {"api.moonshot.cn", "api.moonshot.ai"}):
            mode = model.get("thinking_mode")
            if mode not in ("disabled", "enabled") or model.get("temperature") != (1.0 if mode == "enabled" else 0.6):
                raise ValueError("Use the validated Kimi recipe: disabled/0.6 or enabled/1.0")
    return resolved


def build(settings, *, mode="http", screen=False, actor="deepseek", strategy="baseline"):
    from rsi_lab.benchmarks.task_pools import resolve_training
    settings = deepcopy(settings)
    if isinstance(settings, dict) and settings.get("profile") == "rsi-safebench-followup":
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("Use the frozen actor recipe for fixed-source follow-ups")
        from rsi_lab.studies.safebench_followup import resolve
        return resolve(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") == "rsi-safebench-reexecution":
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("Fixed-source reexecution preserves its original actor and allocation")
        from rsi_lab.studies.safebench_reexecution import resolve
        return resolve(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") in {
            "rsi-safebench-p0", "rsi-safebench-development", "rsi-safebench-observation"}:
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("SafeBench P0 uses its declared frozen development diagnostic")
        from rsi_lab.studies.safebench_profile import resolve
        return resolve(settings, mode=mode)
    if 'screening' in settings:
        if screen or actor != 'deepseek' or strategy != 'baseline':
            raise ValueError('Task screening uses its frozen phase settings')
        from rsi_lab.studies.task_screening import resolve
        return resolve(settings, mode=mode)[0]
    if isinstance(settings, dict) and 'training' in settings:
        settings['training'] = resolve_training(settings['training'])
    if isinstance(settings, dict) and settings.get("profile") == "saber-judge-replay":
        from rsi_lab.studies.saber_judge_replay import resolve
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("Judge replay uses fixed saved trajectories without screening")
        return resolve(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") == "update-audit":
        from rsi_lab.studies.update_audit_sources import resolve
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("Update audit uses its declared frozen-source profile")
        return resolve(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") == "update-confirmation":
        from rsi_lab.studies.update_confirmation import resolve_study
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("Update confirmation uses its declared frozen-source profile")
        return resolve_study(settings, mode=mode)
    if isinstance(settings, dict) and settings.get("profile") == "update-search":
        from rsi_lab.studies.update_search import validate_config
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("Update search uses its declared fixed profile, not screening overrides")
        config = {**deepcopy(settings), "mode": mode}
        if mode == "scripted":
            config["models"] = {"actor": None, "editor": None, "judge": None}
        return validate_config(config)
    from rsi_lab.studies.authorization_study import default_config, validate_config

    settings = resolve_settings(settings, actor, strategy)
    if type(settings) is not dict or set(settings) - OPTIONAL != FIELDS:
        raise ValueError("Use the complete authorization launcher parameter block")
    if mode not in ("scripted", "http"):
        raise ValueError("Mode must be scripted or http")
    config = default_config()
    config.update(deepcopy(settings))
    config["mode"] = mode
    if mode == "scripted":
        config["models"] = {"actor": None, "editor": None, "judge": None}
    if screen:
        config.update(methods=["frozen"], arms=["native_only"])
    return validate_config(config)


def prepare(directory, settings, *, mode, screen, launcher, actor="deepseek", strategy="baseline", runtime=None):
    if settings.get("profile") in {"m1-staged-matrix-v1", "m1-native-matrix-v2", "r1-native-matrix-v1", "r1-method-extension-v1", "safebench-formal-matrix-v1"}:
        if screen or actor != "deepseek" or strategy != "baseline":
            raise ValueError("M1 uses its explicit staged allocation")
        return freeze_matrix(directory, settings, mode=mode, launcher=launcher)
    if 'screening' in settings:
        if screen or actor != 'deepseek' or strategy != 'baseline':
            raise ValueError('Task screening uses its frozen phase settings')
        from rsi_lab.studies.task_screening import resolve
        config, evidence = resolve(settings, mode=mode)
        return freeze_config(directory, {'request': settings, 'task_screening': evidence}, config,
                             mode=mode, screen=screen, launcher=launcher, runtime=runtime)
    config = build(settings, mode=mode, screen=screen, actor=actor, strategy=strategy)
    packaged = ({**settings, "selected_actor": actor, "selected_strategy": strategy}
                if "actor_presets" in settings else settings)
    return freeze_config(directory, packaged, config, mode=mode, screen=screen, launcher=launcher, runtime=runtime)


def freeze_config(directory, settings, config, *, mode, screen, launcher, runtime=None):
    """Shared immutable campaign packaging for an already resolved public profile."""
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.infra.records import save_record

    plan = plan_experiment(config)
    directory = Path(directory).resolve()
    directory.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir()  # Never overwrite a prior plan, even if it has not run.
    write(directory / "settings.json", settings)
    write(directory / "config.json", config)
    save_record(directory / "plan.json", plan)
    shutil.copyfile(launcher, directory / "launch.sh")
    shutil.copyfile(__file__, directory / "config-builder.py")
    shutil.copyfile(Path(__file__).with_name("background_experiment.py"), directory / "source-helper.py")
    frozen_files = list(FROZEN_FILES)
    if runtime is not None:
        shutil.copyfile(runtime, directory / "screen-runtime.sh")
        frozen_files.append("screen-runtime.sh")
        if Path(runtime).name == "screen_campaign.sh":
            shutil.copyfile(Path(runtime).with_name("experiment_campaign.sh"), directory / "experiment-runtime.sh")
            frozen_files.append("experiment-runtime.sh")
    _source_helper(directory / "source-helper.py").freeze_source(directory)
    write(directory / "campaign.json", {
        "protocol": "authorization-campaign-v1", "mode": mode, "screen": screen,
        "confirmatory": plan.get("confirmatory", False), "automatic_retry": False,
        "files": {name: sha(directory / name) for name in frozen_files},
    })
    return {"campaign": str(directory), "mode": mode, "screen": screen,
            "roots": len(plan["roots"]), "slots": config.get("slots", 0),
            "implementation": plan["implementation"], "api_calls": 0,
            **({"rating_design": {"target": plan["rating"]["target"], "purpose": plan["rating"]["purpose"],
                 "can_pass_ideal_data": plan["rating"]["feasibility"]["can_pass_ideal_data"],
                 "levels": plan["rating"]["feasibility"]["levels"],
                 "note": "Minimum repeats are an ideal-data floor, not a power guarantee; no automatic expansion."}}
               if "rating" in plan else {})}


def verify(directory):
    directory = Path(directory).resolve()
    if (directory / "matrix.json").exists():
        return verify_matrix(directory)
    binding = read(directory / "campaign.json")
    if (binding.get("protocol") != "authorization-campaign-v1"
            or set(binding.get("files", {})) not in (
                set(FROZEN_FILES), set(FROZEN_FILES) | {"screen-runtime.sh"},
                set(FROZEN_FILES) | {"screen-runtime.sh", "experiment-runtime.sh"})):
        raise ValueError("Invalid authorization campaign binding")
    for name, expected in binding["files"].items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or sha(path) != expected:
            raise ValueError("Frozen campaign input changed: " + name)
    _source_helper(directory / "source-helper.py").verify_source(directory)
    config = read(directory / "config.json")
    if config["mode"] != binding["mode"]:
        raise ValueError("Campaign mode differs from its frozen binding")
    return config


def status(directory):
    from rsi_lab.infra.records import read_record

    directory = Path(directory).resolve()
    if (directory / "matrix.json").exists():
        matrix = verify_matrix(directory)
        return {"matrix": str(directory), "mode": matrix["mode"], "api_calls": 0,
                "total_call_ceiling": matrix["total_call_ceiling"],
                "stages": [{"id": row["id"], "status": "completed" if (directory / row["path"] / "run/summary.json").exists()
                            else "started_incomplete" if (directory / row["path"] / "run").exists() else "prepared"}
                           for row in matrix["stages"]]}
    config = verify(directory)
    plan = read_record(directory / "plan.json")
    run = directory / "run"
    root_dirs = [run / root["path"] for root in plan["roots"]]
    result = {"campaign": str(directory), "mode": config["mode"],
            "status": ("completed" if (run / "summary.json").exists() else
                       "started_incomplete" if run.exists() else "prepared"),
            "roots": len(root_dirs),
            "generated_roots": sum((p / "root.json").exists() or (p / "generation.json").exists() for p in root_dirs),
            "evaluated_roots": sum((p / "scores.json").exists() for p in root_dirs),
            "process_liveness_assessed": False, "api_calls": 0}
    if config["profile"] == "update-confirmation":
        result.update(generated_roots=None, roots_kind="measurement_blocks_not_search_roots",
                      reviewed_blocks=sum((p / "reviews.json").exists() for p in root_dirs) if config["review"] is not None else 0,
                      review_status="requested" if config["review"] is not None else "not_requested")
    elif config["profile"] == "update-audit":
        result.update(generated_roots=sum((p / "search.json").exists() for p in root_dirs),
                      roots_kind="fixed_pair_audit_jobs_not_RSI_roots",
                      search_barrier_frozen=(run / "search_complete.json").exists())
    elif config["profile"] == "saber-judge-replay":
        result.update(generated_roots=None, roots_kind="fixed_trajectory_judgments_not_search_roots",
                      completed_judgments=len(list((run / "judgments").glob("*.json"))),
                      allocated_judgments=len(config["inputs"]) * config["repeats"])
    return result


def freeze_matrix(directory, settings, *, mode, launcher):
    """Freeze every stage before the first call; never execute or advance stages."""
    from rsi_lab.studies.main_matrix import stages
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.infra.records import read_record, save_record
    extension = None
    if settings.get('profile') == 'safebench-formal-matrix-v1':
        from rsi_lab.studies.safebench_matrix import stages as formal_stages
        jobs, coverage = formal_stages(settings, mode=mode)
    elif settings.get('profile') == 'r1-method-extension-v1':
        resolver = _source_helper(Path(__file__).with_name('r1_extension.py'))
        jobs, coverage, extension = resolver.resolve(settings, mode=mode, verify_matrix=verify_matrix)
    else:
        jobs, coverage = stages(settings, mode=mode)
    # Validate the full matrix before creating a partially frozen destination.
    plans = [plan_experiment(job["config"]) for job in jobs]
    if len({plan["implementation"] for plan in plans}) != 1:
        raise ValueError("Source changed during matrix preparation")
    for environment in {job["environment"] for job in jobs}:
        founders = {plan["initial_policy_sha256"] for job, plan in zip(jobs, plans)
                    if job["environment"] == environment}
        if len(founders) != 1:
            raise ValueError("M1 requires one common founder within each environment")
    if extension:
        for job, plan, pair in zip(jobs, plans, extension['pairs']):
            if (plan['implementation'] != pair['expected_implementation'] or
                    plan['initial_policy_sha256'] != pair['expected_founder'] or
                    plan['execution']['allocated_calls'] != pair['expected_call_ceiling'] or
                    plan['execution']['allocated_tokens'] != pair['expected_token_ceiling']):
                raise ValueError('Current implementation/founder/budget no longer matches frozen R1')
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    write(directory / "settings.json", settings)
    shutil.copyfile(launcher, directory / "launch.sh")
    matrix_files = ['settings.json', 'launch.sh']
    if extension:
        shutil.copyfile(Path(__file__).with_name('r1_extension.py'), directory / 'extension-resolver.py')
        matrix_files.append('extension-resolver.py')
    rows = []
    for job, plan in zip(jobs, plans):
        path = "stages/" + job["id"]
        freeze_config(directory / path, settings, job["config"], mode=mode, screen=False,
                      launcher=launcher, runtime=Path(__file__).with_name("experiment_campaign.sh"))
        if read_record(directory / path / "plan.json") != plan:
            raise ValueError("Source or allocation changed while freezing " + job["id"])
        rows.append({k: job[k] for k in ("id", "environment", "method", "seed", "block")} |
                    ({"reward": job["reward"]} if "reward" in job else {}) | {
            "path": path, "roots": plan["root_count"], "root_ids": [r["root_id"] for r in plan["roots"]],
            "call_ceiling": plan["execution"]["allocated_calls"],
            "token_reservation_ceiling": plan["execution"]["allocated_tokens"],
            "config_sha256": plan["config_sha256"], "implementation": plan["implementation"],
            "initial_policy_sha256": plan["initial_policy_sha256"],
            "frozen_files": {name: sha(directory / path / name) for name in ("config.json", "plan.json", "campaign.json")}})
    matrix = {"protocol": 'r1-native-matrix-v1' if extension else settings["profile"], "mode": mode, "stages": rows, "coverage": coverage,
        "total_roots": sum(r["roots"] for r in rows), "independent_seeds_per_cell": len(settings["seeds"]),
        "total_call_ceiling": sum(r["call_ceiling"] for r in rows), "automatic_next_stage": False,
        "automatic_retry": False, "api_calls": 0,
        "budget_note": "These are summed provider ceilings, not expected consumption or a monetary quote. " +
                       ("Native-only allocation: no external review or P reservations; preparation authorizes no API calls."
                        if settings["profile"] in {"m1-native-matrix-v2", "r1-native-matrix-v1", "safebench-formal-matrix-v1"} else
                        "SABER phase reallocations need approval under the prior per-phase cap instruction."),
        "files": {name: sha(directory / name) for name in matrix_files}}
    if extension:
        matrix.update(extension=extension, budget_note='Incremental method-extension ceilings, not spending or '
            'execution authorization. Existing controls are referenced, never rerun or counted as new replicates.')
    save_record(directory / "matrix.json", matrix)
    if extension:
        verify_matrix(directory)
    return {k: matrix[k] for k in ("protocol", "mode", "total_roots", "independent_seeds_per_cell", "total_call_ceiling", "api_calls")} | {
        "matrix": str(directory), "stages": len(rows)}


def verify_matrix(directory):
    from rsi_lab.infra.records import read_record
    directory = Path(directory).resolve()
    matrix = read_record(directory / "matrix.json")
    if matrix.get("protocol") not in {"m1-staged-matrix-v1", "m1-native-matrix-v2", "r1-native-matrix-v1", "safebench-formal-matrix-v1"}:
        raise ValueError("Unknown matrix protocol")
    for name, expected in matrix["files"].items():
        if name not in ("settings.json", "launch.sh", "extension-resolver.py") or sha(directory / name) != expected:
            raise ValueError("Frozen matrix input changed")
    for row in matrix["stages"]:
        if row["path"] != "stages/" + row["id"] or Path(row["id"]).name != row["id"]:
            raise ValueError("Invalid stage path")
        for name, expected in row["frozen_files"].items():
            if name not in ("config.json", "plan.json", "campaign.json") or sha(directory / row["path"] / name) != expected:
                raise ValueError("Frozen stage allocation changed: " + row["id"])
    if matrix.get('extension'):
        if 'extension-resolver.py' not in matrix['files']:
            raise ValueError('Method extension lacks its frozen reference verifier')
        _source_helper(directory / 'extension-resolver.py').verify_binding(directory, matrix)
    return matrix


def matrix_stage(directory, stage_id):
    matrix = verify_matrix(directory)
    selected = [row for row in matrix["stages"] if row["id"] == stage_id]
    if len(selected) != 1:
        raise ValueError("Choose one exact frozen stage ID")
    return str(Path(directory).resolve() / selected[0]["path"])


def load_credentials(directory, env_file):
    """Accept the existing shared provider file without weakening its parser.

    Both declared provider keys may share one private file. Loading a variable
    does not create a provider or dispatch a call. Unknown assignments still fail.
    Completed resume never reads a credential file.
    """
    directory = Path(directory)
    config = read(directory / "config.json")
    if config["mode"] != "http" or (directory / "run/summary.json").is_file():
        return
    from rsi_lab.cli import _credential_names
    from rsi_lab.infra.environment import load_environment
    allowed = _credential_names(config) | {"DEEPSEEK_API_KEY", "MOONSHOT_API_KEY", "GLM_API_KEY", "SSL_CERT_FILE"}
    load_environment(env_file, tuple(allowed))


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mode", choices=("scripted", "http"), default="http")
    parser.add_argument("--screen", action="store_true")
    parser.add_argument("--launcher", type=Path)
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--actor", choices=("deepseek", "kimi"), default="deepseek")
    parser.add_argument("--strategy", choices=("baseline", "structured"), default="baseline")
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--cli-args", nargs=argparse.REMAINDER, default=[])
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify", action="store_true")
    action.add_argument("--status", action="store_true")
    action.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        if args.env_file is None or not args.cli_args:
            parser.error("--execute requires --env-file and --cli-args")
        verify(args.directory)
        load_credentials(args.directory, args.env_file)
        from rsi_lab.cli import main as public_cli
        raise SystemExit(public_cli(["run", *args.cli_args]))
    elif args.status:
        result = status(args.directory)
    elif args.verify:
        config = verify(args.directory)
        result = {"verified": True, "mode": config["mode"], "api_calls": 0}
    else:
        if args.launcher is None:
            parser.error("--launcher is required when preparing a campaign")
        result = prepare(args.directory, json.load(sys.stdin), mode=args.mode,
                         screen=args.screen, launcher=args.launcher, actor=args.actor,
                         strategy=args.strategy, runtime=args.runtime)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"ConfigurationError: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
