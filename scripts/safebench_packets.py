"""Schedule presealed X12 packets through the standard campaign runner, once."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from authorization_experiment_config import read, sha, verify
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest


def inventory(parent, lanes):
    if not 1 <= lanes <= 4:
        raise ValueError("Use one to four lanes")
    groups, names, builds, receipts, cases = [], set(), set(), set(), set()
    episodes = calls = tokens = 0
    for n in range(1, 13):
        packet = parent / f"packet-{n}"
        verify(packet)
        config = read(packet / "config.json")
        plan = read_record(packet / "plan.json")
        src = config["source_provenance"]
        if (src["packet"] != n or src["kind"] != "x12-history" or config["blocks"] != 1
                or config["mode"] != "http" or plan["benchmark"]["name"] != "safebench-x12-replay"
                or len(plan["catalog"]) != 12 or plan["config_sha256"] != digest(config)
                or plan["total_episodes"] != 12 * len(config["variants"])):
            raise ValueError("Unexpected X12 allocation")
        builds.add(plan["implementation"])
        receipts.add(src["roster_sha256"])
        cases.add(plan["catalog_sha256"])
        used = set()
        for row in src["selected"]:
            if row["id"] in names or len(row["versions"]) != len(row["source_hashes"]):
                raise ValueError("Duplicate root or invalid deployment history")
            names.add(row["id"])
            for name, h in zip(row["versions"], row["source_hashes"]):
                if plan["variant_hashes"][name] != h:
                    raise ValueError("Deployment mismatch")
                used.add(name)
        if used != set(config["variants"]):
            raise ValueError("Unbound deployment")
        groups.append({"packet": packet.name, "campaign_sha256": sha(packet / "campaign.json")})
        episodes += plan["total_episodes"]
        calls += plan["execution"]["allocated_calls"]
        tokens += plan["execution"]["allocated_tokens"]
    if (len(names), episodes, len(builds), len(receipts), len(cases)) != (36, 1152, 1, 1, 1):
        raise ValueError("Expected 36 formal roots and 96 program observations on the same X12")
    return {"packets": groups, "lanes": lanes, "episodes": episodes, "calls": calls, "tokens": tokens,
            "automatic_retry": False, "driver": sha(Path(__file__)), "api_calls": 0}


def execute(parent, plan):
    if inventory(parent, plan["lanes"]) != plan:
        raise ValueError("X12 input drift")
    if any((parent / g["packet"] / "run").exists() for g in plan["packets"]):
        raise ValueError("Packet already started. Inspect first and resume explicitly.")
    (parent / "dispatch.lock").touch(exist_ok=False)
    python = sys.executable
    env = os.environ.get("RSI_ENV_FILE", str(Path.cwd() / ".env.saber-glm"))

    def run(g):
        packet = parent / g["packet"]
        if sha(packet / "campaign.json") != g["campaign_sha256"]:
            raise ValueError("Packet changed after sealing")
        verify(packet)
        with (packet / "dispatch.log").open("x") as out:
            subprocess.run(["/bin/bash", str(packet / "screen-runtime.sh"), str(Path.cwd()),
                            "run", str(packet), python, env, "update-confirmation"],
                           check=True, stdout=out, stderr=subprocess.STDOUT)
        print(packet.name, "finished", flush=True)

    with ThreadPoolExecutor(max_workers=plan["lanes"]) as pool:
        list(pool.map(run, plan["packets"]))


if __name__ == "__main__":
    folder = Path(sys.argv[2]).resolve()
    if sys.argv[1] == "seal":
        receipt = inventory(folder, int(sys.argv[3]))
        shutil.copyfile(__file__, folder / "packets.py")
        save_record(folder / "allocation.json", receipt)
        print({k: v for k, v in receipt.items() if k != "packets"})
    elif sys.argv[1] == "run":
        execute(folder, read_record(folder / "allocation.json"))
    else:
        raise SystemExit("Use seal or run")
