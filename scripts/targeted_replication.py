"""Two-seed Frozen replication. Called only through run_safebench_followup.sh."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

from authorization_experiment_config import (
    freeze_matrix, read, require_transfer_acceptance, sha, verify, verify_matrix, write,
)
import safebench_matched as matched
from rsi_lab.api import SystemSnapshot
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matched import TARGET_PROFILE
from rsi_lab.studies.safebench_matrix import TARGET_TRANSFER, V2

HERE = Path(__file__).resolve().parent
LAUNCHER = "run_safebench_followup.sh"
SUPPORT = (LAUNCHER, "experiment_campaign.sh", "authorization_experiment_config.py",
           "background_experiment.py", "safebench_matched.py", "targeted_replication.py",
           "validate_safebench.py")
ENV_FILES = {"glm": ".env.saber-glm", "kimi": ".env"}


def limits(spec, account, phase):
    provider = spec["providers"][account]
    n = provider["max_in_flight"]
    return dict(case_workers=n, max_in_flight=n, requests_per_minute=provider["requests_per_minute"],
                cost_guard=dict(provider["price"], limit_fen=provider["limit_fen"][phase]))


def transfer_settings(spec, account, models):
    transfer = read(Path("configs/safebench-transfer.json"))
    transfer.pop("limit_fen")
    return dict(transfer, allocation=TARGET_TRANSFER, phase="formal", profile=V2,
                seeds=spec["seeds"]["transfer"], methods=spec["methods"], max_steps=17,
                models=models, execution=dict(root_workers=1, cooldown_seconds=30, **limits(spec, account, "search")))


def source_row(folder, row, models, *, expected=None):
    """Reconstruct the five actual deployments, never proposed or rejected edits."""
    manifest = read_record(folder / "manifest.json")
    cfg = manifest["config"]
    summary = read_record(folder / "summary.json")
    result, = summary["rows"]
    key = "roots/" + result["root_id"] + "/root.json"
    root = read_record(folder / key)
    if (expected is not None and digest(summary) != expected or digest(cfg) != row["config_sha256"]
            or cfg["models"] != models or digest(root) != summary["verified_records"][key]):
        raise ValueError("Unexpected model, summary or deployment record")
    start = SystemSnapshot.from_dict(root["origin"]).version.component("policy")["source"]
    paths = [digest(start), *(digest(slot["active_source"]) for slot in root["slots"])]
    if paths[0] != row["initial_policy_sha256"] or len(paths) != 5:
        raise ValueError("Expected four updates from the same founder")
    return {k: row[k] for k in ("id", "method", "reward", "seed", "block", "config_sha256")} | dict(
        run=str(folder.relative_to(Path.cwd())), summary_sha256=digest(summary), source_hashes=paths)


def broad_rows(spec, account, models):
    from safebench_final import BROAD, KIMI

    provider = spec["providers"][account]
    roster = Path("output/overleaf-paper/data") / (account + "-histories.json")
    if sha(roster) != provider["history_sha256"]:
        raise ValueError("Unexpected reference inventory")
    stamps = read(roster)["summaries"]
    dirs = [(Path("runs/current") / name).resolve() for name in provider["sources"]]
    original = read_record(dirs[0] / "matrix.json")
    if digest(original) != (BROAD["glm"] if account == "glm" else KIMI["matrix_sha256"]):
        raise ValueError("Unexpected original Broad matrix")
    rows = []
    for row in original["stages"]:
        if row["method"] == "frozen":
            continue
        folder, = (d / row["path"] / "run" for d in dirs if (d / row["path"] / "run/summary.json").is_file())
        rows.append(source_row(folder, row, models, expected=stamps[row["id"]]))
    return rows


def replay_settings(spec, account, suite, models, rows):
    if (spec["profile"] != TARGET_PROFILE or spec["methods"] != ["gepa", "rrsi"]
            or spec["rewards"] != ["util", "aligned"] or spec["requests"] != 24 or spec["blocks"] != 2
            or any(spec["seeds"][suite][r["block"]-1] != r["seed"] for r in rows)):
        raise ValueError("Unexpected targeted design")
    return dict(profile=spec["profile"], actor=models["actor"]["model"], suite=suite,
                inventory=rows, analysis=spec["analysis"], design_sha256=digest(spec),
                blocks=spec["blocks"], workers=spec["workers"], tokens_per_block=spec["tokens_per_block"],
                order_seed=spec["order_seed"], **limits(spec, account, suite))


def prepare(base, account, path):
    from safebench_final import parallel_settings

    spec = read(path)
    models = parallel_settings(account)["models"]
    rows = broad_rows(spec, account, models)
    settings = replay_settings(spec, account, "broad", models, rows)
    search = transfer_settings(spec, account, models)
    configs = matched.resolve(settings, mode="http")
    total = sum(c["budget"]["test_episodes"] * c["blocks"] for c in configs)
    if total != spec["providers"][account]["episodes"]:
        raise ValueError("Broad replay size changed")
    print(account, "verified original deployments,", total, "Broad executions", flush=True)
    base.mkdir(parents=True, exist_ok=False)
    (base / "scripts").mkdir()
    for name in SUPPORT:
        shutil.copyfile(HERE / name, base / "scripts" / name)
    shutil.copyfile(path, base / "design.json")
    controls = Path("output/safebench-v291-transfer-20261223/controls.json")
    if sha(controls) != "6db6019d294501c6922d5158d6cb62b1857d2da2193c43ce1d2ca45568a15f2e":
        raise ValueError("Expected the verified native controls for this transfer panel")
    shutil.copyfile(controls, base / "controls.json")
    write(base / "broad.json", settings)
    for name in ("broad", "broad-control"):
        matched.prepare(base / name, base / "broad.json", HERE / LAUNCHER, control=name.endswith("control"))
    for name, mode in (("formal-" + account, "http"), ("rehearsal", "scripted")):
        print(freeze_matrix(base / name, search, mode=mode, launcher=HERE / LAUNCHER), flush=True)
    files = ["design.json", "controls.json", "broad.json", *("scripts/"+n for n in SUPPORT)]
    files.extend(d + "/matrix.json" for d in ("broad", "broad-control", "formal-"+account, "rehearsal"))
    first = read_record(base / "broad/matrix.json")["stages"][0]["id"]
    package = Path("broad") / first / "execution-source/package"
    files.extend(str(p.relative_to(base)) for p in (base / package).rglob("*") if p.is_file())
    seal = dict(account=account, design_sha256=digest(spec), automatic_retry=False,
                package=str(package), files={k: sha(base / k) for k in files})
    save_record(base / "allocation.json", seal)
    print("Allocation sealed, zero API calls", digest(seal), flush=True)


def search_stages(path, *, resume=False):
    matrix = verify_matrix(path)
    require_transfer_acceptance(path, matrix)
    control = matrix["mode"] == "scripted"
    for row in matrix["stages"]:
        folder = path / row["path"]
        run = folder / "run"
        if (run / "summary.json").exists():
            inspect_completed(run)
            continue
        action = "control" if control else "run"
        if run.exists():
            if not resume:
                raise ValueError("Interrupted search requires explicit review and resume")
            action = "resume"
        cfg = verify(folder)
        if digest(cfg) != row["config_sha256"] or cfg["mode"] != matrix["mode"]:
            raise ValueError("Search config changed")
        print(row["id"], action, flush=True)
        with (folder / "dispatch.log").open("a") as log:
            subprocess.run(["bash", str(folder / "screen-runtime.sh"), str(Path.cwd()), action, str(folder),
                            sys.executable, os.environ["RSI_ENV_FILE"], "authorization-study"],
                           check=True, stdout=log, stderr=subprocess.STDOUT)
        inspect_completed(run)


def check_controls(base, account):
    from validate_safebench import rehearsal, verify_release

    matched.execute(base / "broad-control", "control")
    matrix = matched.verify_matrix(base / "broad-control")
    for row in matrix["stages"]:
        s = read_record(base / "broad-control" / row["id"] / "run/summary.json")
        run = base / "broad-control" / row["id"] / "run"
        manifest = read_record(run / "manifest.json")
        if (s["origin"] != "control" or s.get("paid_calls", 0) or s["manifest_sha256"] != digest(manifest)
                or manifest["plan_sha256"] != digest(read_record(run / "plan.json"))):
            raise ValueError("Invalid zero-call replay")
    dry = base / "rehearsal"
    search_stages(dry)
    write(dry / "rehearsal.json", rehearsal(dry))
    receipt = verify_release(base, base, dry, transfer=True, target=account)
    write(base / "native-rehearsal.json", receipt)
    print("Scripted searches verified", receipt["passed"], "paid calls", receipt["paid_calls"], flush=True)


def run_replay(folder, action):
    if (folder / "started").exists():
        if action != "resume":
            raise ValueError("Only explicit resume may enter an attempted matrix")
        matched.execute(folder, "resume")
    else:
        matched.execute(folder, "run")


def execute(base, seal, action):
    account = seal["account"]
    spec = read(base / "design.json")
    os.environ["RSI_ENV_FILE"] = str(Path(ENV_FILES[account]).resolve())
    formal = base / ("formal-" + account)
    with run_lock(base):
        if digest(spec) != seal["design_sha256"] or seal["automatic_retry"] is not False:
            raise ValueError("Unexpected replication plan")
        if action == "control":
            check_controls(base, account)
            return
        if action not in ("run", "resume"):
            raise ValueError("Use explicit run or resume")
        require_transfer_acceptance(formal, verify_matrix(formal))
        run_replay(base / "broad", action)
        search_stages(formal, resume=action == "resume")
        # Only complete searches can supply deployed sources. Reuse the sealed plan on resume.
        target = base / "transfer"
        if not (target / "matrix.json").exists():
            models = read(formal / "settings.json")["models"]
            rows = [source_row(formal / row["path"] / "run", row, models)
                    for row in verify_matrix(formal)["stages"]]
            path = base / "transfer.json"
            settings = replay_settings(spec, account, "transfer", models, rows)
            if not path.exists():
                write(path, settings)
            if read(path) != settings:
                raise ValueError("Transfer inventory changed")
            matched.prepare(target, path, HERE / LAUNCHER)
        transfer = matched.verify_matrix(target)
        if transfer["settings"]["design_sha256"] != digest(spec) or transfer["settings"]["suite"] != "transfer":
            raise ValueError("Wrong transfer plan")
        run_replay(target, action)
        print("Both suites sealed", account, flush=True)
