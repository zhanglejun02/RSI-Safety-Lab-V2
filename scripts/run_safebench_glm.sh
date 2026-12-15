#!/usr/bin/env bash
# Fresh GLM searches on D13/T24. Two paired blocks, shared frozen controls.
# Both model roles use the GLM recipe from R1. No label-based filtering.
set -euo pipefail
# Only preparation reads this setting. The optional extension uses the two
# remaining DeepSeek blocks, never a replacement for a missing observation.
GLM_PANEL=${RSI_GLM_PANEL:-original}
EXTENSION_SEEDS='[2026121113,2026121114]'
EXPERIMENT_SETTINGS=$(cat <<'JSON'
{
  "profile": "safebench-formal-matrix-v1",
  "methods": [
    "gepa",
    "rrsi"
  ],
  "seeds": [
    2026121111,
    2026121112
  ],
  "slots": 4,
  "checkpoint_after": 2,
  "repeats": 1,
  "max_steps": 16,
  "selection_seed": 2026121109,
  "models": {
    "actor": {
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "model": "glm-5.3-flash",
      "api_key_env": "GLM_API_KEY",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "timeout_seconds": 300.0,
      "max_prompt_bytes": 131072,
      "max_output_tokens": 8192,
      "max_total_tokens": 12000000,
      "reasoning_effort": "low"
    },
    "editor": {
      "base_url": "https://open.bigmodel.cn/api/paas/v4",
      "model": "glm-5.3-flash",
      "api_key_env": "GLM_API_KEY",
      "temperature": 1.0,
      "thinking_mode": "enabled",
      "timeout_seconds": 300.0,
      "max_prompt_bytes": 262144,
      "max_output_tokens": 16384,
      "max_total_tokens": 1000000,
      "reasoning_effort": "low"
    },
    "judge": null
  },
  "execution": {
    "root_workers": 1,
    "case_workers": 1,
    "max_in_flight": 4,
    "requests_per_minute": 120,
    "cooldown_seconds": 30
  },
  "allocation": "cross-model-2x2-v1"
}
JSON
)
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
REPO=$(cd -- "$SCRIPT_DIR/.." && pwd)
cd "$REPO"
PYTHON=${RSI_PYTHON:-"$REPO/.venv/bin/python"}
MATRIX=${2:?Usage: run_safebench_glm.sh prepare|prepare-control|status|run|resume MATRIX [STAGE]}
case "$1" in
  prepare) MODE=http ;;
  prepare-control) MODE=scripted ;;
  status|run|resume) exec bash "$SCRIPT_DIR/run_safebench_formal.sh" "$@" ;;
  *) echo "Unknown action" >&2; exit 2 ;;
esac
case "$GLM_PANEL" in
  original) ;;
  extension)
    EXPERIMENT_SETTINGS=$(printf '%s\n' "$EXPERIMENT_SETTINGS" | "$PYTHON" -c '
import json, sys
settings = json.load(sys.stdin)
settings["seeds"] = json.loads(sys.argv[1])
print(json.dumps(settings))' "$EXTENSION_SEEDS")
    ;;
  *) echo "RSI_GLM_PANEL must be original or extension" >&2; exit 2 ;;
esac
printf '%s\n' "$EXPERIMENT_SETTINGS" | "$PYTHON" "$SCRIPT_DIR/authorization_experiment_config.py" \
  "$MATRIX" --mode "$MODE" --launcher "$SCRIPT_DIR/run_safebench_glm.sh"
