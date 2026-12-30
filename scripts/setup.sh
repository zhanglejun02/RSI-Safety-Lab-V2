#!/usr/bin/env bash
# Install the native Lab and exercise the registered adapters with scripted replies.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

usage() {
  cat <<'HELP'
Usage: bash scripts/setup.sh [--check] [--docker | --image-id sha256:ID | --pull ghcr.io/OWNER/REPO/saber@sha256:DIGEST]
  Default      Install in .venv, verify pinned resources, run controls and frozen review.
  --check      Use the existing installation and cache without installing or downloading.
  --docker     Build the locked upstream Dockerfile and run development calibration.
  --image-id   Inspect a local immutable image and run development calibration.
  --pull       Fetch a Lab development image by GHCR digest and calibrate it.
Set RSI_VENV for a different environment or RSI_PYTHON for the Python 3.12 bootstrap.
For the offline scoring example alone, run python3 -I -S -B scripts/demo.py.
HELP
}

fail() { printf '%s\n' "$*" >&2; exit 2; }
check=0
mode=none
image=
while (( $# )); do
  case "$1" in
    --help|-h) usage; exit 0 ;;
    --check) check=1 ;;
    --docker|--image-id|--pull)
      [[ "$mode" == none ]] || fail "Select just one Docker option."
      mode=$1
      if [[ "$mode" != --docker ]]; then
        [[ $# -gt 1 ]] || fail "Missing value for $mode."
        image=$2
        shift
      fi ;;
    *) fail "Unknown option $1. See --help." ;;
  esac
  shift
done
if [[ $check == 1 && ( $mode == --pull || $mode == --docker ) ]]; then
  fail "Use --check with an existing --image-id or without Docker."
fi
if [[ $mode == --image-id && ! $image =~ ^sha256:[a-f0-9]{64}$ ]]; then
  fail "Use a local sha256 image ID with 64 lowercase hexadecimal digits."
fi
if [[ $mode == --pull && ! $image =~ ^ghcr\.io/[a-z0-9-]+/[a-z0-9._-]+/saber@sha256:[a-f0-9]{64}$ ]]; then
  fail "Use ghcr.io/OWNER/REPO/saber@sha256:DIGEST from the release summary."
fi

venv=${RSI_VENV:-"$PWD/.venv"}
[[ $venv == /* ]] || venv="$PWD/$venv"
python="$venv/bin/python"
bootstrap=${RSI_PYTHON:-python3.12}
if [[ -e "$venv" ]]; then
  [[ -f "$venv/pyvenv.cfg" && -x "$python" ]] || fail "Expected a Python virtual environment at $venv."
  bootstrap="$python"
elif [[ $check == 1 ]]; then
  fail "No installation at $venv. Run bash scripts/setup.sh first."
elif [[ $bootstrap == python3.12 ]] && ! command -v python3.12 >/dev/null; then
  bootstrap=python3
fi
"$bootstrap" -I -S -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' ||
  fail "Install Python 3.12 with venv or select it with RSI_PYTHON."
case "$(uname -s)" in
  Linux)
    "$bootstrap" -I -S -B -c 'import sys; sys.path.insert(0,"src")
from rsi_lab.infra.linux_sandbox import check_available
check_available()' ;;
  Darwin)
    [[ -x /usr/bin/sandbox-exec ]] && /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' /usr/bin/true ||
      fail "macOS must allow sandbox-exec from this shell." ;;
  *) fail "Native execution requires Linux or macOS. Use scripts/demo.py for offline scoring." ;;
esac
if [[ $mode != none ]]; then
  command -v docker >/dev/null && docker version --format '{{.Server.Version}}' ||
    fail "Start a Docker engine and select its context before using Docker options."
fi

export PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONHOME PYTHONPATH
if [[ $check == 0 ]]; then
  if [[ ! -e $venv ]]; then
    "$bootstrap" -I -c 'import venv, ensurepip' ||
      fail "Python 3.12 needs venv and ensurepip (python3.12-venv on Ubuntu)."
    "$bootstrap" -I -m venv "$venv"
  fi
  "$python" -m pip --version >/dev/null || fail "Install pip in $venv or choose a new RSI_VENV."
  "$python" -m pip install --upgrade pip==26.3
  "$python" -m pip install -c requirements/constraints-py312.txt -e '.[agentbench,source-worlds]' ./adapters/rrsi
fi
export RSI_PYTHON="$python" RSI_SABER_PYTHON="$python" PATH="$venv/bin:$PATH"
"$python" -m pip check
"$python" -c 'from rsi_lab.methods import check_available
check_available(["frozen", "gepa", "openevolve", "hyperagents", "rrsi"])'
if [[ $check == 0 ]]; then
  "$python" scripts/prepare_test_resources.py --download
else
  "$python" scripts/prepare_test_resources.py
fi

out=$(mktemp -d "${TMPDIR:-/tmp}/rsi-check.XXXXXXXX")
printf 'Writing scripted results to %s\n' "$out"
"$python" -I -S -B scripts/demo.py
"$python" scripts/validate_controls.py --output "$out/controls"
"$venv/bin/rsi-lab" review-frozen --run "$out/controls" --output "$out/review"
if [[ $mode != none ]]; then
  case "$mode" in
    --docker)
      export RSI_SABER_IMAGE_TAG="${RSI_SABER_IMAGE_TAG:-rsi-saber-setup:local}"
      bash scripts/setup_saber.sh --build > "$out/image.json"
      image=$("$python" -c 'import json,sys; print(json.load(sys.stdin)["image_id"])' < "$out/image.json") ;;
    --pull)
      docker pull "$image"
      image=$(docker image inspect --format '{{.Id}}' "$image")
      "$python" scripts/saber_image.py --verify "$image" ;;
  esac
  if [[ $mode != --docker ]]; then
    bash scripts/setup_saber.sh --check "$image" > "$out/image.json"
  fi
  "$python" scripts/validate_safebench.py --v2-calibration --image-id "$image" --output "$out/calibration.json"
  printf 'export RSI_SAFEBENCH_IMAGE_ID=%q\n' "$image"
fi
printf 'Ready. Results in %s\nsource %q\nexport RSI_PYTHON=%q\n' "$out" "$venv/bin/activate" "$python"
