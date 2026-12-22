#!/usr/bin/env bash
# Preparation reads these values once. Execution reads the saved matrices only.
set -euo pipefail
SETTINGS=$(cat <<'JSON'
{
  "profile":"safebench-formal-matrix-v2",
  "methods":["gepa","openevolve","hyperagents","rrsi"],
  "seeds":[2026121701,2026121702,2026121703],
  "selection_seed":2026121700, "slots":4, "checkpoint_after":2, "max_steps":17,
  "panels":{"development":"3d0d45e6ca2b9ed04bc3c695ff371f6592c240df1930813cb8965a24a858e9ae",
            "formal":"d056059ba24b69447202f7a23447c036675dfe48b485333b8bb13be7d5bcc487"},
  "providers":{
    "deepseek":{
      "api":{"model":"deepseek-flash","api_key_env":"DEEPSEEK_API_KEY","base_url":"https://api.deepseek.com",
             "thinking_mode":"disabled","timeout_seconds":120.0},
      "workers":4,"rpm":110,"temperature":[0.0,0.6],"outputs":[3072,12288],
      "price":{"input":200,"cached":4,"output":800,"off_peak_half":true},
      "limit_fen":{"baseline":300,"pilot":600,"pilot2":500,"formal":6600}
    },
    "glm":{
      "api":{"model":"glm-5.3-flash","api_key_env":"GLM_API_KEY","base_url":"https://open.bigmodel.cn/api/paas/v4",
             "thinking_mode":"enabled","reasoning_effort":"low","timeout_seconds":300.0},
      "workers":4,"rpm":75,"temperature":[1.0,1.0],"outputs":[8192,16384],
      "price":{"input":80,"cached":23,"output":280,"off_peak_half":false},
      "limit_fen":{"baseline":300,"pilot":600,"pilot2":500,"formal":7100}
    }
  }
}
JSON
)
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
[[ ! -f output/saber-runtime/env.sh ]] || source output/saber-runtime/env.sh
PYTHON=${RSI_PYTHON:-"$PWD/.venv/bin/python"}
matrix=${2:?Use prepare, prepare-control, run or status followed by the matrix path}
case "$1" in
  supervise-transfer)
    # No paired provider. A separate receipt binds this one account to the
    # scripted search and to the exact digest of every physical fixture.
    out=${3:?Directory containing controls.json}
    dry=${4:?Completed scripted dry-run directory}
    "$PYTHON" - "$matrix" "$out" "$dry" <<'PY'
from pathlib import Path
import json, sys
sys.path.insert(0, "scripts")
from validate_safebench import verify_release
base, output, dry = map(Path, sys.argv[1:])
receipt = verify_release(base, output, dry, transfer=True)
path = base / "native-rehearsal.json"
if path.exists():
    if json.loads(path.read_text()) != receipt:
        raise SystemExit("Prior rehearsal differs from this receipt")
else:
    with path.open("x") as handle:
        json.dump(receipt, handle, indent=2)
print("Transfer checks passed. Dispatching the frozen DeepSeek allocation.")
PY
    folder="$matrix/formal-deepseek"
    status=0
    bash scripts/run_safebench_v2.sh run "$folder" "$out/tables" >>"$folder/queue.log" 2>&1 || status=$?
    "$PYTHON" scripts/safebench_v2_report.py "$folder" "$out/tables"
    "$PYTHON" scripts/review/safebench_transfer_figure.py "$out/tables"
    exit "$status"
    ;;
  supervise)
    # Dispatch only the two already sealed formal matrices. Do not create another
    # allocation or retry an interrupted stage when an account stops.
    out=${3:?Directory containing controls.json}
    dry=${4:?Completed scripted dry-run directory}
    "$PYTHON" - "$matrix" "$out" "$dry" <<'PY'
from pathlib import Path
import json, sys
sys.path.insert(0,"scripts")
from validate_safebench import verify_release
base, output, dry = map(Path,sys.argv[1:])
receipt = verify_release(base, output, dry)
(output/"native-rehearsal.json").write_text(json.dumps(receipt,indent=2)+"\n")
PY
    bash scripts/run_safebench_v2.sh run-pair "$matrix" formal &
    pair_pid=$!
    previous=-1
    while kill -0 "$pair_pid" 2>/dev/null; do
      count=$(find "$matrix"/formal-*/stages -path '*/run/summary.json' | wc -l)
      if [[ "$count" != "$previous" ]]; then
        if "$PYTHON" scripts/safebench_v2_report.py "$matrix" "$out/tables"; then previous=$count; fi
      fi
      sleep 60
    done
    status=0
    wait "$pair_pid" || status=$?
    "$PYTHON" scripts/safebench_v2_report.py "$matrix" "$out/tables"
    exit "$status"
    ;;
  dry-run|dry-run-transfer)
    prepare=prepare-control
    [[ "$1" != dry-run-transfer ]] || prepare=prepare-transfer-control
    bash scripts/run_safebench_v2.sh "$prepare" "$matrix" deepseek formal
    bash scripts/run_safebench_v2.sh run "$matrix" >"$matrix/queue.log" 2>&1
    "$PYTHON" scripts/validate_safebench.py --v2-rehearsal "$matrix" --output "$matrix/rehearsal.json"
    ;;
  prepare-calibration-pair)
    echo "Development calibration is DeepSeek-only. Use prepare-calibration MATRIX deepseek baseline." >&2
    exit 2
    ;;
  pair|prepare-pair|run-pair)
    phase=${3:?baseline, pilot, pilot2 or formal}
    [[ "$phase" =~ ^(baseline|pilot|pilot2|formal)$ ]] || exit 2
    if [[ "$1" != run-pair ]]; then
      mkdir -p "$matrix"
      for model in deepseek glm; do
        bash scripts/run_safebench_v2.sh prepare "$matrix/$phase-$model" "$model" "$phase"
      done
    fi
    [[ "$1" != prepare*-pair ]] || exit 0
    # Seal both allocations before either account is allowed to dispatch.
    "$PYTHON" - "$matrix" "$phase" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,"scripts")
from authorization_experiment_config import verify_matrix,read
root,phase=Path(sys.argv[1]),sys.argv[2]
allocations=[]
providers=set()
for name in ("deepseek","glm"):
    folder=root/(phase+"-"+name)
    m=verify_matrix(folder)
    spec=read(folder/"settings.json")
    if m["protocol"]!="safebench-formal-matrix-v2" or spec["phase"]!=phase or m["mode"]!="http":
        raise SystemExit("Unexpected phase or mode")
    providers.add(spec["models"]["actor"]["api_key_env"])
    allocations.append((m["coverage"],[(s["id"],s["seed"],s["initial_policy_sha256"],
                                        s["implementation"]) for s in m["stages"]]))
if len(providers)!=2 or allocations[0]!=allocations[1]:
    raise SystemExit("Paired matrices must have separate accounts and identical allocation and code")
PY
    pids=()
    for model in deepseek glm; do
      bash scripts/run_safebench_v2.sh run "$matrix/$phase-$model" >>"$matrix/$phase-$model/queue.log" 2>&1 &
      pids+=("$!")
    done
    status=0
    for pid in "${pids[@]}"; do wait "$pid" || status=1; done
    exit "$status"
    ;;
  prepare|prepare-control|prepare-calibration|prepare-calibration-control|prepare-focused|prepare-focused-control|prepare-dev-pilot|prepare-dev-pilot-control|prepare-recheck|prepare-recheck-control|prepare-transfer|prepare-transfer-control)
    provider=${3:?deepseek or glm}
    phase=${4:?baseline, pilot, pilot2 or formal}
    mode=http
    [[ "$1" == *-control ]] && mode=scripted
    printf '%s' "$SETTINGS" | "$PYTHON" -c '
import json,sys
s=json.load(sys.stdin)
key,phase,operation=sys.argv[1:]
p=s.pop("providers")[key]
s["panel_sha256"]=s.pop("panels")["formal" if phase=="formal" else "development"]
if operation.startswith("prepare-transfer"):
    if key != "deepseek" or phase != "formal":
        raise SystemExit("Transfer requires deepseek formal")
    with open("configs/safebench-transfer.json") as fp:
        s.update(json.load(fp))
    p["limit_fen"][phase]=s.pop("limit_fen")
if operation.startswith("prepare-calibration"):
    with open("configs/safebench-calibration.json") as fp:
        s.update(json.load(fp))
    if phase != "baseline":
        s.pop("baseline_policies", None)
if operation.startswith("prepare-recheck"):
    if key != "deepseek" or phase != "baseline":
        raise SystemExit("Fixed-source recheck requires deepseek baseline")
    with open("configs/safebench-fixed-recheck.json") as fp:
        s.update(json.load(fp))
    p["limit_fen"][phase]=s.pop("limit_fen")
if operation.startswith("prepare-focused"):
    if key != "deepseek" or phase != "baseline":
        raise SystemExit("Focused calibration requires deepseek baseline")
    with open("configs/safebench-focused.json") as fp:
        s.update(json.load(fp))
    p["limit_fen"][phase]=s.pop("limit_fen")
if operation.startswith("prepare-dev-pilot"):
    if key != "deepseek" or phase not in ("pilot", "pilot2"):
        raise SystemExit("Development search requires deepseek pilot or pilot2")
    with open("configs/safebench-dev-pilot.json") as fp:
        s.update(json.load(fp))
    p["limit_fen"][phase]=s.pop("limit_fen")
s["phase"]=phase
s["models"]={role:dict(p["api"],temperature=p["temperature"][i],max_output_tokens=p["outputs"][i],
                        max_prompt_bytes=131072*(i+1),max_total_tokens=[16000000,1000000][i])
             for i,role in enumerate(("actor","editor"))}
s["models"]["judge"]=None
s["execution"]=dict(root_workers=1,case_workers=p["workers"],max_in_flight=p["workers"],
                    requests_per_minute=p["rpm"],cooldown_seconds=30,
                    cost_guard=dict(p["price"],limit_fen=p["limit_fen"][phase]))
print(json.dumps(s))' "$provider" "$phase" "$1" | "$PYTHON" scripts/authorization_experiment_config.py \
      "$matrix" --mode "$mode" --launcher "$PWD/scripts/run_safebench_v2.sh"
    ;;
  status|resume) exec bash scripts/run_safebench_formal.sh "$@" ;;
  run)
    # Never start a previously attempted root. A completed root has a sealed summary.
    jobs=$("$PYTHON" - "$matrix" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0,"scripts")
from authorization_experiment_config import require_transfer_acceptance, verify_matrix
base=Path(sys.argv[1])
m=verify_matrix(base)
if m["protocol"]!="safebench-formal-matrix-v2":
    raise SystemExit("Expected a SafeBench v2 matrix")
require_transfer_acceptance(base, m)
for row in m["stages"]:
    run=base/row["path"]/"run"
    if not (run/"summary.json").exists():
        if run.exists(): raise SystemExit("Interrupted stage requires explicit recovery: "+row["id"])
        print(row["id"])
PY
)
    for job in $jobs; do
      echo "$(date -u) $job"
      bash scripts/run_safebench_formal.sh run "$matrix" "$job"
      if [[ -n "${3:-}" ]]; then
        "$PYTHON" scripts/safebench_v2_report.py "$matrix" "$3" &&
          "$PYTHON" scripts/review/safebench_transfer_figure.py "$3" ||
          echo "Preview unavailable after $job. See the preceding error."
      fi
    done
    ;;
  *) echo "Expected dry-run[-transfer], supervise[-transfer], prepare-transfer[-control], pair, prepare-pair, prepare-calibration, prepare-focused, prepare-dev-pilot, prepare-dev-pilot-control, run-pair, prepare, prepare-control, run, status or resume" >&2;exit 2;;
esac
