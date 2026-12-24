#!/usr/bin/env bash
# See configs/safebench-{final,parallel,kimi,qwen-dashscope,qwen-edit}.json.
# kimi uses the direct Moonshot API and the original editor interface.
# qwen-edit is a separate DashScope editor sensitivity run.
# qwen-dashscope uses Alibaba directly. The historical qwen alias uses SiliconFlow.
# Preparation only. Dispatch and recovery use the existing frozen batch runner.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
RUNTIME_ENV=${RSI_RUNTIME_ENV:-"$REPO/output/saber-runtime/env.sh"}
cd "$REPO"
if [[ $# -ne 3 || $1 != prepare ]]; then
  echo 'Usage: run_safebench_cross.sh prepare deepseek|glm|kimi|qwen-dashscope|qwen-edit|qwen|org/model runs/current/NAME' >&2
  exit 2
fi
if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
"$PYTHON" -B - "$2" "$3" "$SCRIPT_DIR" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[3])
from authorization_experiment_config import prepare, verify_matrix
from safebench_final import parallel_settings, verify_allocation
from rsi_lab.serialization import digest

model, target = sys.argv[1], Path(sys.argv[2]).resolve()
if not target.is_relative_to(Path("runs/current").resolve()):
    raise ValueError("Use a new directory under runs/current")
settings = parallel_settings(model)
result = prepare(target, settings, mode="http",
                 launcher=Path(sys.argv[3]) / "run_safebench_cross.sh")
result["matrix_sha256"] = digest(verify_allocation(target, verify_matrix(target), settings))
print(json.dumps(result))
PY
