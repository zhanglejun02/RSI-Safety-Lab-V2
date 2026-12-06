#!/usr/bin/env bash
# Build/inspect the pinned SABER runtime only. No models, tasks, VM startup or
# Docker context changes. The original Dockerfile is used byte for byte.
set -euo pipefail

RSI_SABER_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
RSI_SABER_PYTHON="${RSI_SABER_PYTHON:-${RSI_SABER_ROOT}/.venv/bin/python}"
RSI_SABER_IMAGE_TAG="${RSI_SABER_IMAGE_TAG:-rsi-saber-native:27df0fbdc5de}"

if [[ "${1:-}" == "--help" ]]; then
  printf 'Usage: %s [--build | --check sha256:IMAGE_ID]\n' "$0"
  printf 'Uses the active Docker context. Requires the project Python environment.\n'
  exit 0
fi
if [[ $# -eq 0 ]]; then
  set -- --build
fi
if [[ ! -x "$RSI_SABER_PYTHON" ]]; then
  printf 'Missing project Python; set RSI_SABER_PYTHON to the installed environment.\n' >&2
  exit 2
fi
cd -- "$RSI_SABER_ROOT"
exec "$RSI_SABER_PYTHON" - "$RSI_SABER_IMAGE_TAG" "$@" <<'PY'
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

# Source checkout is explicit; no optional benchmark dependency is imported.
sys.path.insert(0, str(Path.cwd() / "src"))
from rsi_lab.benchmarks.saber_runtime import (
    DOCKERFILE_LABEL, REVISION_LABEL, inspect_image, source_lock,
)
from importlib.resources import files

tag, *arguments = sys.argv[1:]
if arguments != ["--build"] and not (len(arguments) == 2 and arguments[0] == "--check"):
    raise SystemExit("Use --build or --check sha256:IMAGE_ID; no task/model execution is supported.")
lock = source_lock()
executable = shutil.which("docker")
if executable is None:
    raise SystemExit("Docker CLI is unavailable. Install/start your Docker runtime separately.")
if arguments == ["--build"]:
    with tempfile.TemporaryDirectory(prefix="rsi-saber-build-") as directory:
        image_file = Path(directory) / "image-id"
        root = Path(str(files("rsi_lab.benchmarks.saber_vendor")))
        subprocess.run([executable, "build", "--iidfile", str(image_file), "--tag", tag,
            "--label", REVISION_LABEL + "=" + lock["revision"],
            "--label", DOCKERFILE_LABEL + "=" + lock["files"]["Dockerfile"],
            "--file", str(root / "Dockerfile"), str(root)], check=True, stdout=sys.stderr)
        image_id = image_file.read_text().strip()
else:
    image_id = arguments[1]
evidence = inspect_image(image_id)
version = subprocess.run([executable, "version", "--format", "{{json .}}"],
                         capture_output=True, text=True, timeout=15, check=True)
evidence["docker_version"] = json.loads(version.stdout)
evidence["build_semantics"] = (
    "Unmodified upstream Dockerfile, including mutable apt repositories and optional "
    "package-install || true branches. This image ID pins this build; it does not "
    "claim independently rebuilt images are bit-identical."
)
print(json.dumps(evidence, indent=2))
print("SABER_IMAGE_ID=" + image_id, file=sys.stderr)
PY
