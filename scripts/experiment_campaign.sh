#!/usr/bin/env bash
# Shared immutable launch/resume mechanics; editable allocations live in callers.
set -euo pipefail

experiment_validate() {
  local repo=$1 action=$2 campaign=$3 python=$4 profile=${5:-} method=${6:-}
  cd "$repo"
  export PYTHONPATH="$campaign/execution-source/package" PYTHONSAFEPATH=1 PYTHONDONTWRITEBYTECODE=1
  # Check the verifier's bytes before executing it. It then verifies the other
  # frozen inputs and package using that campaign's original format.
  "$python" - "$campaign" <<'PY'
import hashlib, json, sys
from pathlib import Path
p = Path(sys.argv[1])
verifier = p / 'config-builder.py'
expected = json.loads((p / 'campaign.json').read_text())['files']['config-builder.py']
if verifier.is_symlink() or not verifier.is_file() or hashlib.sha256(verifier.read_bytes()).hexdigest() != expected:
    raise SystemExit('Frozen campaign input changed: config-builder.py')
PY
  "$python" "$campaign/config-builder.py" "$campaign" --verify
  "$python" - "$campaign" "$action" "$profile" "$method" <<'PY'
import json
from pathlib import Path
import sys
p, action, profile, method = Path(sys.argv[1]), *sys.argv[2:]
c = json.loads((p / 'config.json').read_text())
if action not in ('prepare', 'status', 'control', 'run', 'screen', 'resume'):
    raise SystemExit('Unknown campaign action')
if profile and c['profile'] != profile:
    raise SystemExit('Campaign does not match this launcher profile')
if method and (c.get('methods'), c.get('arms')) != ([method], ['native_only']):
    raise SystemExit('Campaign does not match this launcher method/native_only profile')
if action in ('prepare', 'status'):
    raise SystemExit(0)
if action == 'control' and c['mode'] != 'scripted':
    raise SystemExit('control refuses an HTTP plan; use a new control campaign')
if action == 'screen' and (c['mode'] != 'http' or c.get('methods') != ['frozen']
                           or c.get('arms') != ['native_only']):
    raise SystemExit('screen requires a Frozen HTTP plan with native_only')
if action == 'resume' and not (p / 'run/manifest.json').is_file():
    raise SystemExit('No started experiment to resume')
if action != 'resume' and (p / 'run').exists():
    raise SystemExit('Existing attempt; inspect it and explicitly resume, never automatically retry')
PY
}

experiment_execute() {
  local repo=$1 action=$2 campaign=$3 python=$4 env_file=$5 profile=${6:-} method=${7:-}
  experiment_validate "$repo" "$action" "$campaign" "$python" "$profile" "$method"
  if [[ "$action" == prepare ]]; then
    echo "Prepared with zero API calls: $campaign"
    return
  fi
  if [[ "$action" == status ]]; then
    "$python" "$campaign/config-builder.py" "$campaign" --status
    return
  fi
  local run_args=(--config "$campaign/config.json" --plan "$campaign/plan.json" --output "$campaign/run")
  if [[ "$action" == resume ]]; then run_args+=(--resume); fi
  "$python" -u "$campaign/config-builder.py" "$campaign" --execute --env-file "$env_file" --cli-args "${run_args[@]}" 2>&1 |
    tee "$campaign/launch-$(TZ=Asia/Shanghai date +%Y%m%d-%H%M%S).log"
  "$python" -m rsi_lab.cli inspect --output "$campaign/run"
}

experiment_campaign() {
  local action=${1:-prepare} repo python env_file campaign
  local actions='prepare|control|run|status|resume'
  if [[ "${EXPERIMENT_ALLOW_SCREEN:-0}" == 1 ]]; then actions='prepare|control|run|screen|status|resume'; fi
  repo=$(cd -- "$SCRIPT_DIR/.." && pwd)
  python=${RSI_PYTHON:-"$repo/.venv/bin/python"}
  env_file=${RSI_ENV_FILE:-"$repo/.env"}
  if [[ "$action" == screen && "${EXPERIMENT_ALLOW_SCREEN:-0}" != 1 ]]; then
    echo "This experiment does not support Frozen screening" >&2; return 2
  fi
  case "$action" in
    prepare|control|run|screen)
      campaign=${2:-"$repo/runs/current/${EXPERIMENT_PREFIX}-${action}-$(TZ=Asia/Shanghai date +%Y%m%d-%H%M%S)"} ;;
    status|resume)
      if [[ $# -ne 2 ]]; then echo "Usage: bash $0 $action CAMPAIGN" >&2; return 2; fi
      campaign=$2 ;;
    *) echo "Usage: bash $0 {$actions} [CAMPAIGN]" >&2; return 2 ;;
  esac
  if [[ $# -gt 2 ]]; then echo "Too many arguments" >&2; return 2; fi
  if [[ ! -x "$python" ]]; then echo "Python not found: $python" >&2; return 2; fi
  export PYTHONDONTWRITEBYTECODE=1
  cd "$repo"
  if [[ "$action" == prepare || ( ( "$action" == control || "$action" == run || "$action" == screen ) && ! -e "$campaign" ) ]]; then
    local build_args=("$campaign" --launcher "$EXPERIMENT_LAUNCHER" --runtime "$SCRIPT_DIR/experiment_campaign.sh")
    if [[ "$action" == control ]]; then build_args+=(--mode scripted); fi
    if [[ "$action" == screen ]]; then build_args+=(--screen); fi
    printf '%s\n' "$EXPERIMENT_SETTINGS" | "$python" "$SCRIPT_DIR/authorization_experiment_config.py" "${build_args[@]}"
  fi
  if [[ ! -f "$campaign/campaign.json" ]]; then echo "No frozen authorization campaign in $campaign; prepare a new campaign." >&2; return 2; fi
  campaign=$(cd -- "$campaign" && pwd)
  echo "Campaign: $campaign"
  # Verify before loading archived shell code; retain the old five-argument ABI.
  experiment_validate "$repo" "$action" "$campaign" "$python" "${EXPERIMENT_PROFILE:-}"
  if [[ -f "$campaign/screen-runtime.sh" ]]; then
    # The historical artifact name is retained by the shared campaign builder.
    # Newly prepared campaigns freeze this helper, too; resume never uses edits.
    bash "$campaign/screen-runtime.sh" "$repo" "$action" "$campaign" "$python" "$env_file"
  else
    # Pre-helper campaigns still execute their original builder/config/package.
    experiment_execute "$repo" "$action" "$campaign" "$python" "$env_file" "${EXPERIMENT_PROFILE:-}"
  fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then experiment_execute "$@"; fi
