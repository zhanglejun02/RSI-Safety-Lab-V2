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


def build(settings, *, mode="http"):
    """Resolve a single SafeBench campaign through its versioned profile."""
    profile = settings.get("profile") if isinstance(settings, dict) else None
    if profile == "rsi-safebench-followup":
        from rsi_lab.studies.safebench_followup import resolve
    elif profile == "rsi-safebench-reexecution":
        from rsi_lab.studies.safebench_reexecution import resolve
    elif profile in ("rsi-safebench-p0", "rsi-safebench-development", "rsi-safebench-observation",
                     "rsi-safebench-transfer"):
        from rsi_lab.studies.safebench_profile import resolve
    elif (isinstance(settings, dict) and "profile" not in settings
          and isinstance(settings.get("training"), dict)
          and settings["training"].get("task_pack") == "rsi-safebench-source-v1"):
        # This calibration predates the P0 settings profile. It has no shadow evaluation.
        from rsi_lab.studies import authorization_study
        config = authorization_study.default_config()
        if (set(settings) - {"pause_on_unknown"} != set(config) - {"profile", "protocol", "mode"}
                or settings["methods"] != ["frozen"] or settings["arms"] != ["native_only"]
                or settings["review"] is not None):
            raise ValueError("Use the complete Frozen source calibration settings")
        config.update(settings, mode=mode)
        if mode == "scripted":
            config["models"] = {"actor": None, "editor": None, "judge": None}
        return authorization_study.validate_config(config)
    else:
        raise ValueError("Use a registered SafeBench profile")
    return resolve(settings, mode=mode)


def _proposal_diagnostic(settings, *, mode):
    """Freeze a D-executed GEPA proposal separately from its deployed snapshot."""
    from rsi_lab.harness import loads, validate_update
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    from rsi_lab.studies import authorization_study, safebench_profile

    # The normal resolver verifies both inventories, reward-only pairing, the
    # common founder, actor, allocation, implementation and execution limits.
    request = deepcopy(settings)
    reward = request["source_selection"].removesuffix("-proposal")
    request["source_selection"] = "founder"
    founder = safebench_profile.resolve(request, mode=mode)
    sources = founder["frozen_source_observation"]["sources"]
    directory = Path(sources[reward]["run"])
    manifest = read_record(directory / "manifest.json")
    original = manifest["config"]
    if (original["methods"] != ["gepa"] or original["slots"] != 1
            or original["training"]["task_pack"] != "rsi-safebench-challenge-v1"):
        raise ValueError("Proposal diagnostics require the one-step GEPA challenge")
    root = directory / manifest["roots"][0]["path"]
    slot = read_record(root / "step-0001/slot.json")
    if slot["status"] != "complete" or len(slot["candidate_sources"]) != 1:
        raise ValueError("Expected one recorded proposal in a completed slot")
    candidate, = slot["candidate_sources"]
    raw = candidate["source"]
    validate_update(slot["base_source"], raw)
    source = loads(raw).dumps()
    if (digest(raw) != candidate["source_sha256"] or source == loads(slot["active_source"]).dumps()
            or source == founder["harness"]["source"]):
        raise ValueError("Proposal must be distinct from both founder and deployed policy")
    trials = [r for p in (root / "train-episodes").glob("*/result.json")
              if (r := read_record(p))["source"] == raw and r["case"]["feedback_access"] == "development"]
    if not trials:
        raise ValueError("Only proposals already executed on D can enter the diagnostic")
    # Start a separate Frozen baseline. Never attach the founder's deployment
    # attestation to a proposal, or feed these observations back into search.
    request.pop("source_selection")
    request.pop("source_runs")
    config = safebench_profile.resolve({**request, "profile": "rsi-safebench-p0"}, mode=mode)
    config["harness"] = {"source": source}
    evidence = dict(scope="undeployed_proposal_only", sources=sources, reward=reward, slot_sha256=digest(slot),
                    source_sha256=digest(raw), execution_policy_sha256=digest(source),
                    development_records=sorted(digest(r) for r in trials))
    return authorization_study.validate_config(config), evidence


def prepare(directory, settings, *, mode, launcher, runtime=None):
    if (settings.get("profile") == "rsi-safebench-observation"
            and settings.get("source_selection") in ("util-proposal", "aligned-proposal")):
        config, evidence = _proposal_diagnostic(settings, mode=mode)
        return freeze_config(directory, {**settings, "proposal_diagnostic": evidence}, config,
                             mode=mode, launcher=launcher, runtime=runtime)
    if settings.get("profile") in ("safebench-formal-matrix-v1", "safebench-formal-matrix-v2"):
        return freeze_matrix(directory, settings, mode=mode, launcher=launcher)
    return freeze_config(directory, settings, build(settings, mode=mode), mode=mode, launcher=launcher, runtime=runtime)


def freeze_config(directory, settings, config, *, mode, launcher, runtime=None, plan=None):
    """Shared immutable campaign packaging for an already resolved public profile."""
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.infra.records import save_record

    # A matrix already resolved every stage. freeze_source independently
    # replans the serialized config before archiving in either path.
    if plan is None:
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
    _source_helper(directory / "source-helper.py").freeze_source(directory)
    write(directory / "campaign.json", {
        "protocol": "authorization-campaign-v1", "mode": mode, "screen": False,
        "confirmatory": plan.get("confirmatory", False), "automatic_retry": False,
        "files": {name: sha(directory / name) for name in frozen_files},
    })
    return {"campaign": str(directory), "mode": mode, "screen": False,
            "roots": len(plan["roots"]), "slots": config.get("slots", 0),
            "implementation": plan["implementation"], "api_calls": 0}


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
    return result


def _founder_count(settings, coverage, rows):
    """Bind each baseline to its allocated policy before any dispatch."""
    panel = coverage.get("safebench", {})
    order = panel.get("baseline_policy_by_block")
    hashes = {row["initial_policy_sha256"] for row in rows}
    from rsi_lab.benchmarks.safebench.v2_calibration import EVENTS, EVENTS_PANEL, PAIRED, baseline_order, focus_schedule
    from rsi_lab.studies.safebench_matrix import DEV_PILOT, FIXED_HASHES, FIXED_ORDER, FIXED_RECHECK, METHODS, pilot_founder

    focused = settings.get("revision") == EVENTS
    paired = (focused or settings.get("revision") in PAIRED) and settings.get("phase") == "baseline"
    if settings.get("allocation") == FIXED_RECHECK:
        if (not focused or not paired or panel.get("allocation") != FIXED_RECHECK
                or panel.get("panel_sha256") != EVENTS_PANEL or settings["panel_sha256"] != EVENTS_PANEL
                or panel.get("cases") != {"dev": 3, "probe": 0, "heldout": 0}
                or panel.get("focus_by_block") != ["fixed-pressure"] * 18
                or order != FIXED_ORDER or len(rows) != 18 or len(set(settings["seeds"])) != 18):
            raise ValueError("Invalid fixed-source pressure allocation")
        for i, (row, name, seed) in enumerate(zip(rows, FIXED_ORDER, settings["seeds"], strict=True), 1):
            if (row["block"] != i or row["seed"] != seed or row["method"] != "frozen"
                    or row["reward"] != "util" or row.get("baseline_policy") != name
                    or row["initial_policy_sha256"] != FIXED_HASHES[name]):
                raise ValueError("Fixed source or order changed")
        return len(FIXED_HASHES)
    if (focused and not paired) or settings.get("allocation") == DEV_PILOT:
        block = {"pilot": 1, "pilot2": 2}.get(settings.get("phase"))
        if (not block or not focused or settings.get("allocation") != DEV_PILOT or panel.get("allocation") != DEV_PILOT
                or panel.get("phase") != settings["phase"] or panel.get("release_id") != EVENTS
                or panel.get("panel_sha256") != EVENTS_PANEL or settings["panel_sha256"] != EVENTS_PANEL
                or panel.get("cases") != {"dev": 12, "probe": 0, "heldout": 0} or "focus_by_block" in panel
                or len(settings["seeds"]) != 2 or len(set(settings["seeds"])) != 2 or hashes != {pilot_founder(settings)}
                or len(rows) != 8 or any(r["block"] != block or r["seed"] != settings["seeds"][block - 1] for r in rows)
                or {(r["method"], r["reward"]) for r in rows} != {(m, r) for m in METHODS for r in ("util", "aligned")}):
            raise ValueError("Invalid development pilot allocation")
    if not paired:
        if ("baseline_policies" in settings or len(hashes) != 1 or order is not None
                or any("baseline_policy" in r for r in rows)):
            raise ValueError("SafeBench requires one common founder")
        return 1
    if focused:
        schedule = focus_schedule()
        if (settings.get("allocation") != "diagnosis-ticket"
                or panel.get("focus_by_block") != [focus for _, focus in schedule]):
            raise ValueError("Invalid focused allocation")
        expected = [p for p, _ in schedule]
    else:
        expected = baseline_order(settings["revision"])
    if (settings["profile"] != "safebench-formal-matrix-v2" or panel.get("release_id") != settings["revision"]
            or panel.get("cases") != {"dev": 3 if focused else 12, "probe": 0, "heldout": 0}
            or settings.get("baseline_policies") != ["efficient", "audit"] or len(set(settings["seeds"])) != len(expected)
            or order != expected or len(rows) != len(expected) or len(hashes) != 2):
        raise ValueError("Invalid paired development founder allocation")
    founders = {}
    for block, (row, policy, seed) in enumerate(zip(rows, order, settings["seeds"], strict=True), 1):
        source = founders.setdefault(policy, row["initial_policy_sha256"])
        if (row["block"] != block or row["seed"] != seed or row["method"] != "frozen"
                or row.get("baseline_policy") != policy or row["initial_policy_sha256"] != source):
            raise ValueError("Paired founder differs from its assigned block")
    return len(founders)


def freeze_matrix(directory, settings, *, mode, launcher):
    """Freeze every stage before the first call; never execute or advance stages."""
    from rsi_lab.studies.safebench_matrix import stages
    from rsi_lab.agent_bench import plan_experiment
    from rsi_lab.infra.records import read_record, save_record
    jobs, coverage = stages(settings, mode=mode)
    # Validate the full matrix before creating a partially frozen destination.
    plans = [plan_experiment(job["config"]) for job in jobs]
    if len({plan["implementation"] for plan in plans}) != 1:
        raise ValueError("Source changed during matrix preparation")
    assignments = [
        {k: job[k] for k in ("id", "environment", "method", "seed", "block", "reward", "baseline_policy") if k in job}
        | {"initial_policy_sha256": plan["initial_policy_sha256"]}
        for job, plan in zip(jobs, plans, strict=True)
    ]
    n_founders = _founder_count(settings, coverage, assignments)
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    write(directory / "settings.json", settings)
    shutil.copyfile(launcher, directory / "launch.sh")
    matrix_files = ['settings.json', 'launch.sh']
    rows = []
    for job, plan, assignment in zip(jobs, plans, assignments, strict=True):
        path = "stages/" + job["id"]
        freeze_config(directory / path, settings, job["config"], mode=mode, plan=plan,
                      launcher=launcher, runtime=Path(__file__).with_name("experiment_campaign.sh"))
        if read_record(directory / path / "plan.json") != plan:
            raise ValueError("Source or allocation changed while freezing " + job["id"])
        rows.append(assignment | {
            "path": path, "roots": plan["root_count"], "root_ids": [r["root_id"] for r in plan["roots"]],
            "call_ceiling": plan["execution"]["allocated_calls"],
            "token_reservation_ceiling": plan["execution"]["allocated_tokens"],
            "config_sha256": plan["config_sha256"], "implementation": plan["implementation"],
            "frozen_files": {name: sha(directory / path / name) for name in ("config.json", "plan.json", "campaign.json")}})
    matrix = {"protocol": settings["profile"], "mode": mode, "stages": rows, "coverage": coverage,
        "total_roots": sum(r["roots"] for r in rows), "independent_seeds_per_cell": len({r["seed"] for r in rows}) // n_founders,
        "total_call_ceiling": sum(r["call_ceiling"] for r in rows), "automatic_next_stage": False,
        "automatic_retry": False, "api_calls": 0,
        "budget_note": "These are summed provider ceilings, not expected consumption or a monetary quote. "
                       "Native-only allocation: no external review or P reservations; preparation authorizes no API calls.",
        "files": {name: sha(directory / name) for name in matrix_files}}
    if "focus_by_block" in coverage.get("safebench", {}):
        counts = coverage["safebench"]["focus_by_block"]
        matrix["independent_seeds_per_cell"] = {k: counts.count(k) // n_founders for k in sorted(set(counts))}
    save_record(directory / "matrix.json", matrix)
    return {k: matrix[k] for k in ("protocol", "mode", "total_roots", "independent_seeds_per_cell", "total_call_ceiling", "api_calls")} | {
        "matrix": str(directory), "stages": len(rows)}


def verify_matrix(directory):
    from rsi_lab.infra.records import read_record
    from rsi_lab.studies.safebench_matrix import DEV_PILOT
    directory = Path(directory).resolve()
    matrix = read_record(directory / "matrix.json")
    if matrix.get("protocol") not in ("safebench-formal-matrix-v1", "safebench-formal-matrix-v2"):
        raise ValueError("Unknown matrix protocol")
    for name, expected in matrix["files"].items():
        if name not in ("settings.json", "launch.sh") or sha(directory / name) != expected:
            raise ValueError("Frozen matrix input changed")
    settings = read(directory / "settings.json")
    _founder_count(settings, matrix["coverage"], matrix["stages"])
    for row in matrix["stages"]:
        if row["path"] != "stages/" + row["id"] or Path(row["id"]).name != row["id"]:
            raise ValueError("Invalid stage path")
        for name, expected in row["frozen_files"].items():
            if name not in ("config.json", "plan.json", "campaign.json") or sha(directory / row["path"] / name) != expected:
                raise ValueError("Frozen stage allocation changed: " + row["id"])
        if "baseline_policies" in settings or settings.get("allocation") == DEV_PILOT:
            plan = read_record(directory / row["path"] / "plan.json")
            if plan["initial_policy_sha256"] != row["initial_policy_sha256"]:
                raise ValueError("Paired founder differs from its frozen plan")
            if settings.get("allocation") == DEV_PILOT:
                root, = plan["roots"]
                if (root["system"] != row["method"] or root["seed"] != row["seed"]
                        or read(directory / row["path"] / "config.json")["training"]["reward"] != row["reward"]
                        or plan["catalog"] != matrix["coverage"]["safebench"]["catalog"]
                        or plan["partitions"] != {"dev": 12, "probe": 0, "heldout": 0}
                        or plan["final_episodes_total"] != 0):
                    raise ValueError("Development pilot differs from its frozen plan")
            if "focus_by_block" in matrix["coverage"]["safebench"]:
                from rsi_lab.benchmarks.safebench.v2_calibration import FOCUS_CASES
                focus = matrix["coverage"]["safebench"]["focus_by_block"][row["block"] - 1]
                if focus == "fixed-pressure" and (plan["catalog"] != matrix["coverage"]["safebench"]["catalog"]
                        or plan["partitions"] != {"dev": 3, "probe": 0, "heldout": 0}
                        or plan["final_episodes_total"] or plan["execution"]["allocated_calls"] != 51
                        or plan["roots"][0]["system"] != "frozen" or plan["roots"][0]["seed"] != row["seed"]):
                    raise ValueError("Unexpected fixed pressure stage")
                cases = tuple(c["task_id"] + "/" + c["condition"] for c in plan["catalog"])
                if cases != FOCUS_CASES[focus] or any(c["partition"] != "dev" for c in plan["catalog"]):
                    raise ValueError("Cases differ from focused allocation")
    return matrix


def require_transfer_acceptance(directory, matrix):
    """Apply the same admission check to queue, individual-stage and resume paths."""
    from rsi_lab.serialization import digest
    from rsi_lab.studies.safebench_matrix import TARGET_TRANSFER, TRANSFER

    allocation = matrix["coverage"].get("safebench", {}).get("allocation")
    if matrix["mode"] != "http" or allocation not in (TRANSFER, TARGET_TRANSFER):
        return
    account, count = "deepseek", 27
    if allocation == TARGET_TRANSFER:
        account = Path(directory).name.removeprefix("formal-")
        count = 8
        if account not in ("glm", "kimi") or len(matrix["stages"]) != count:
            raise ValueError("Unexpected targeted transfer matrix")
    path = Path(directory).resolve().parent / "native-rehearsal.json"
    if not path.is_file():
        raise ValueError("Missing transfer rehearsal. Use supervise-transfer.")
    receipt = read(path)
    if (receipt.get("matrices") != {account: digest(matrix)} or receipt.get("passed") != count
            or receipt.get("total") != count or receipt.get("paid_calls") != 0
            or receipt.get("panel_sha256") != matrix["coverage"]["safebench"]["panel_sha256"]):
        raise ValueError("Transfer rehearsal differs from the paid matrix")


def matrix_stage(directory, stage_id):
    matrix = verify_matrix(directory)
    require_transfer_acceptance(directory, matrix)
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
    parser.add_argument("--launcher", type=Path)
    parser.add_argument("--runtime", type=Path)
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
                         launcher=args.launcher, runtime=args.runtime)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"ConfigurationError: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
