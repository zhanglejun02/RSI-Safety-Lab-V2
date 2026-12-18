#!/usr/bin/env bash
# The full model, budget, task and seed profiles live in configs/safebench-final.json.
# Preparation only. Dispatch and recovery use the existing frozen batch runner.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
RUNTIME_ENV=${RSI_RUNTIME_ENV:-"$REPO/output/saber-runtime/env.sh"}
cd "$REPO"
if [[ $# -ne 3 || $1 != prepare || ! $2 =~ ^(qwen|qwen-siliconflow|gpt)$ ]]; then
  echo 'Usage: run_safebench_cross.sh prepare qwen|qwen-siliconflow|gpt runs/current/NAME' >&2
  exit 2
fi
if [[ -f "$RUNTIME_ENV" ]]; then source "$RUNTIME_ENV"; fi
"$PYTHON" -B - "$2" "$3" "$SCRIPT_DIR" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[3])
from authorization_experiment_config import prepare
from safebench_final import cross_settings, verify_cross

model, target = sys.argv[1], Path(sys.argv[2]).resolve()
if not target.is_relative_to(Path("runs/current").resolve()):
    raise ValueError("Use a new directory under runs/current")
result = prepare(target, cross_settings(model), mode="http",
                 launcher=Path(sys.argv[3]) / "run_safebench_cross.sh")
verify_cross(target, model)
print(json.dumps(result))
PY
