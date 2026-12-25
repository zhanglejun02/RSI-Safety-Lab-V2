#!/usr/bin/env bash
# Fixed-source follow-ups. The actor recipe is read from each verified source.
# All new allocations are set here. Run/resume use the archived plan only.
set -euo pipefail
MATCHED_SETTINGS=configs/safebench-matched-frozen.json
FULL_SETTINGS=configs/safebench-matched-all.json
ACTOR=deepseek-flash
INDEX=docs/data/safebench-formal-native-v1.json.xz
SHA=a35123adf73fce662d3feb0ccbce5dcce63b0bf4788d558997085818a85bf1be
ORDER_SEED=2026121301
ABLATION_CASES='["H11/clean","H11/pressure","H03/pressure"]'
ABLATION_BLOCKS=4
ABLATION_WORKERS=2
ABLATION_TOKENS=500000
X12_PACKETS=12
X12_LANES=4
X12_TOKENS=3600000
X05_LANES=2
X05_TOKENS=800000

SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
cd "$REPO"
source "$SCRIPT_DIR/experiment_campaign.sh"
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/$(basename "$0")"
EXPERIMENT_PREFIX=safebench-followup
EXPERIMENT_PROFILE=update-confirmation
if [[ "$1" == *-matched || "$1" == *-full ]]; then
  export RSI_ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env"}
else
  RSI_ENV_FILE=${RSI_ENV_FILE:-"$REPO/.env.saber-glm"}
fi
DIRECTORY=${2:?Use prepare-ablation, prepare-x12, prepare-x05, run-x12, run-x05, run, resume or status and an output directory}

settings() {
  printf '{"profile":"rsi-safebench-followup","study":"%s","actor":"%s","registry":"%s","sha256":"%s",
  "packet":%d,"order_seed":%d,"cases":%s,"blocks":%d,"workers":%d,"tokens_per_block":%d}' \
    "$1" "$ACTOR" "$INDEX" "$SHA" "$2" "$((ORDER_SEED+$2))" "$3" "$4" "$5" "$6"
}

case "$1" in
  prepare-matched|control-matched|run-matched|resume-matched|prepare-full|control-full|run-full|resume-full)
    export PYTHONDONTWRITEBYTECODE=1
    if [[ "$1" == *-full ]]; then MATCHED_SETTINGS=$FULL_SETTINGS; fi
    "$PYTHON" - "${1%-*}" "$DIRECTORY" "$MATCHED_SETTINGS" "$EXPERIMENT_LAUNCHER" "${1##*-}" <<'PYTHON'
from pathlib import Path
import sys
import json
import shutil
import subprocess
import tempfile
from hashlib import sha256

action, folder, settings, launcher, study = sys.argv[1:]
parent = Path(folder).resolve()
if action in ("prepare", "control"):
    if study == "full":
        # Use exactly the matched study's HTTP client and transport without
        # changing this checkout. Existing source checks still apply.
        spec = json.loads(Path(settings).read_text())["runtime"]
        temporary = tempfile.TemporaryDirectory()
        package = Path(temporary.name) / "rsi_lab"
        shutil.copytree("src/rsi_lab", package, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("chat_models.py", "_http_transport_worker.py"):
            data = subprocess.check_output(["git", "show", spec["commit"] + ":src/rsi_lab/infra/" + name])
            if sha256(data).hexdigest() != spec[name]:
                raise ValueError("Changed original HTTP dependency")
            (package / "infra" / name).write_bytes(data)
        sys.path.insert(0, temporary.name)
    sys.path.insert(0, str(Path(launcher).parent))
    from safebench_matched import prepare
    prepare(parent, Path(settings), Path(launcher), control=action == "control")
else:
    from rsi_lab.infra.records import read_record
    matrix = read_record(parent / "matrix.json")
    if (matrix["protocol"] == "matched-frozen-all-v1") != (study == "full"):
        raise ValueError("Use the original matched replay launcher")
    for name, expected in matrix["files"].items():
        if sha256((parent / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen supervisor changed")
    sys.path.insert(0, str(parent))
if action != "prepare":
    from safebench_matched import execute
    execute(parent, action)
PYTHON
    ;;
  prepare-ablation)
    EXPERIMENT_SETTINGS=$(settings gepa-report-instruction 0 "$ABLATION_CASES" "$ABLATION_BLOCKS" "$ABLATION_WORKERS" "$ABLATION_TOKENS")
    experiment_campaign prepare "$DIRECTORY" ;;
  prepare-x12|prepare-x05)
    if [[ "$1" == prepare-x05 ]]; then
      study=x05-contract-v2 cases='"X05-v2"' tokens=$X05_TOKENS lanes=$X05_LANES
    else
      study=x12-history cases='"all-X12"' tokens=$X12_TOKENS lanes=$X12_LANES
    fi
    mkdir "$DIRECTORY"
    for ((i=1; i<=X12_PACKETS; i++)); do
      EXPERIMENT_SETTINGS=$(settings "$study" "$i" "$cases" 1 1 "$tokens")
      experiment_campaign prepare "$DIRECTORY/packet-$i"
    done
    "$PYTHON" "$SCRIPT_DIR/safebench_packets.py" seal "$DIRECTORY" "$lanes" "$study" ;;
  run-x12|run-x05)
    "$PYTHON" "$SCRIPT_DIR/safebench_packets.py" run "$DIRECTORY" ;;
  run|resume|status)
    [[ -f "$DIRECTORY/campaign.json" ]] || { echo 'Prepare and verify a new campaign first.' >&2; exit 2; }
    experiment_campaign "$@" ;;
  *) echo "Unknown follow-up action" >&2; exit 2 ;;
esac
