"""Prepare and supervise the matched-frozen profile via the shared Bash runner."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

from authorization_experiment_config import freeze_config, read, sha, verify
from rsi_lab.agent_bench import plan_experiment
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.infra.runlock import run_lock
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from rsi_lab.studies.safebench_matched import ALL_REQUESTS, FULL_PROFILE, PROFILE, TARGET_PROFILE, resolve


def prepare(parent, path, launcher, *, control=False):
    settings = read(path)
    mode = "scripted" if control else "http"
    configs = resolve(settings, mode=mode)
    if control:
        if settings["profile"] == TARGET_PROFILE:
            configs = [min(configs, key=lambda c: len(c["variants"]))]
        elif settings["profile"] == FULL_PROFILE:
            configs = [next(c for c in configs if c["source_provenance"]["suite"] == suite
                            and len(c["variants"]) == size)
                       for suite, size in (("broad", 1), ("broad", 3), ("transfer", 3))]
        else:
            configs = [configs[0], configs[-1]]
        for config in configs:
            config["blocks"] = 2
            config["execution"]["root_workers"] = 2
    parent.mkdir()
    stages = []
    for config in configs:
        source = config["source_provenance"]
        folder = parent / source["id"]
        plan = plan_experiment(config)
        if {c["case_id"]: digest(c) for c in plan["catalog"]} != {
                k: v["case_sha256"] for k, v in source["cases"].items()}:
            raise ValueError("Replay does not reproduce original case identities")
        freeze_config(folder, settings, config, mode=mode, launcher=launcher,
                      runtime=launcher.with_name("experiment_campaign.sh"), plan=plan)
        stages.append({"id": folder.name, "campaign_sha256": sha(folder / "campaign.json"),
                       "episodes": plan["total_episodes"], "config_sha256": digest(config)})
    for script in (Path(__file__), launcher, launcher.with_name("authorization_experiment_config.py")):
        shutil.copyfile(script, parent / script.name)
    matrix = dict(protocol=settings["profile"], settings=settings, mode=mode, stages=stages, automatic_retry=False,
                  files={n: sha(parent / n) for n in ("safebench_matched.py", launcher.name,
                                                      "authorization_experiment_config.py")})
    save_record(parent / "matrix.json", matrix)
    print("Sealed", len(stages), "packets,", sum(p["episodes"] for p in stages),
          "executions,", mode, "zero API calls", digest(matrix), flush=True)


def verify_matrix(parent):
    matrix = read_record(parent / "matrix.json")
    if (matrix["protocol"] not in (PROFILE, *ALL_REQUESTS) or matrix["protocol"] != matrix["settings"]["profile"]
            or matrix["automatic_retry"] is not False
            or any(sha(parent / n) != h for n, h in matrix["files"].items())):
        raise ValueError("Frozen supervisor changed")
    for row in matrix["stages"]:
        folder = parent / row["id"]
        config = verify(folder)
        if (sha(folder / "campaign.json") != row["campaign_sha256"] or digest(config) != row["config_sha256"]
                or config["source_provenance"]["kind"] != matrix["protocol"]
                or config["mode"] != matrix["mode"] or read(folder / "settings.json") != matrix["settings"]
                or config["execution"]["cost_guard"] != matrix["settings"]["cost_guard"]):
            raise ValueError("Changed matched allocation")
    return matrix


def execute(parent, action):
    with run_lock(parent):
        matrix = verify_matrix(parent)
        if (action == "control") != (matrix["mode"] == "scripted"):
            raise ValueError("Scripted and HTTP campaigns are separate")
        started = parent / "started"
        if action == "resume":
            if not started.exists():
                raise ValueError("No started matrix to resume")
        else:
            started.touch(exist_ok=False)
        for row in matrix["stages"]:
            folder = parent / row["id"]
            run = folder / "run"
            if (run / "summary.json").exists():
                inspect_completed(run)
                continue
            command = "resume" if run.exists() else ("control" if action == "control" else "run")
            if command == "resume" and action != "resume":
                raise ValueError("Inspect the existing attempt before explicit resume")
            if sha(folder / "campaign.json") != row["campaign_sha256"]:
                raise ValueError("Changed campaign")
            verify(folder)
            print(row["id"], command, row["episodes"], flush=True)
            with (folder / "dispatch.log").open("a") as log:
                subprocess.run(["bash", str(folder / "screen-runtime.sh"), str(Path.cwd()), command,
                                str(folder), sys.executable, os.environ.get("RSI_ENV_FILE", str(Path.cwd()/".env")),
                                "update-confirmation"], check=True, stdout=log, stderr=subprocess.STDOUT)
            inspect_completed(run)
            print(row["id"], "verified", flush=True)
