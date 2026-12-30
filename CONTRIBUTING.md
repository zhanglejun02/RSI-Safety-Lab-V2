# Development

## Native setup

Run `bash scripts/setup.sh` from a clean checkout with Python 3.12, `venv` and
`pip` available. The first install uses the network to resolve the pinned packages
and fetch the verified task roster. It installs an editable Lab, source worlds and
the RRSI adapter. Set `RSI_VENV` to use a separate environment and `RSI_PYTHON`
to choose the bootstrap interpreter. To work in the default environment afterwards, run

```bash
source .venv/bin/activate
export RSI_PYTHON="$(command -v python)"
rsi-lab catalog
```

The setup script prints a fresh temporary directory with the scripted run under
`controls/` and the network-disabled review under `review/`. Keep a copy for
long-term use. Rerun `bash scripts/setup.sh --check` to verify the existing
environment and resource cache offline. The independent `python3 -I -S -B scripts/demo.py`
example only needs Python 3.11+ and the checkout.

- **Linux** needs a native 64-bit x86 or ARM host with [Landlock](https://docs.kernel.org/userspace-api/landlock.html)
  ABI 3+, [seccomp filters](https://docs.kernel.org/userspace-api/seccomp_filter.html)
  and `libseccomp.so.2`. On Ubuntu 24.04 the packages are `python3.12-venv` and
  `libseccomp2`. A container or cluster policy may prevent installing these restrictions.
  Run the probe on a supported host if setup reports a kernel denial.
- **macOS** needs permission to run `/usr/bin/sandbox-exec`. If a nested sandbox
  blocks it, use a regular terminal with access to the native sandbox.
- **Docker** is optional for the native matrix. For shell tasks, start the local
  Docker engine and select the intended context before setup. See the
  [image choices and release procedure](docs/rsi-safebench.md#setup).
  These checks keep live providers disabled. Paid experiments require their own
  model settings, credentials and budgets.

For long-running jobs, the optional `scripts/run_in_tmux.sh` wrapper uses
`tmux` on both systems. Only macOS starts `caffeinate`. Linux background
supervisors check the exact worker arguments in `/proc` before resuming.

## Contributor installation

Start with [README](README.md), [current work](docs/HANDOFF.md) and
[architecture](docs/architecture.md). Use Python 3.12, a fresh virtual environment
and the checked-in constraints:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip==26.3
python -m pip install -c requirements/constraints-py312.txt -e '.[agentbench,source-worlds,dev]' ./adapters/rrsi build setuptools wheel
export RSI_PYTHON="$(command -v python)"
python -m pip check
python scripts/prepare_test_resources.py --download
python -m pytest -q
```

The constraints pin resolved dependencies without machine-local paths. Native
optimizer source revisions have separate hash locks. Refresh either deliberately
and rerun the affected controls. The setup command downloads and verifies the pinned SABER task roster in the external cache. Run it without
`--download` to check prerequisites offline. Ordinary experiment preparation
never downloads missing resources. CI uses these same commands.

## Configuration

`rsi-lab config --profile matrix` prints the editable scripted defaults
from `rsi_lab.agent_bench.default_config("matrix")`. Save the output in a
new JSON file if you want to customize it. For an `authorization-study`
configuration, `--execution configs/execution/parallel-conservative.json`
replaces the execution settings during planning. Check the resolved plan
before starting a run. Resume uses the saved settings.

## Changes and validation

Keep first-party code local to the affected interface. Share registries and
runners; add a configuration profile instead of another experiment CLI. Register
methods in `methods.py`; review modules follow the
[versioned review contract](docs/reference/review-protocol.md). A placeholder interface is
not a validated safety method.

Run relevant tests after changes. Execution changes must preserve unknown model
reservations, no automatic retries, snapshot identity, fork isolation, complete
rejected-state isolation, separate admission/activation and read-only completed
resume. Check feedback boundaries when changing projections, probes or reports.
All default tests and CI use scripted providers and zero paid API calls.

Run native acceptance on Linux and macOS with their respective kernel policies.
Exercise both the Harness worker and the separate HyperAgents meta worker.
A skipped isolation check leaves native acceptance unverified. Keep isolation enabled.

Protocol controls establish wiring, not natural effectiveness. For new studies,
freeze tasks, prior exposure, endpoints, budgets and missing-result handling;
keep development/probe/final feedback separate. Review calibration must include
binary-probe granularity, noise rejection and incomplete-evidence blocking across
policy counts. Preserve old raw labels and source identities when adding an
independent diagnostic.

## Release checks

A release additionally needs the full tests, native scripted controls, a clean
wheel installation and frozen-source review:

```bash
python scripts/validate_controls.py --output runs/release-controls
rsi-lab review-frozen --run runs/release-controls --output runs/release-review
python -m build
```

Use a new acceptance directory for each run. Install the built wheel in another
fresh environment with the same constraints and required extras, then execute
controls from outside the checkout to verify packaged resources and entry points.
Do not use a `.pth` pointing to another environment or copy an environment.
Record the exact source, commands, results and any skips in
[validation](docs/validation.md); prior test counts do not validate new changes.

The full suite needs `source-worlds` and the pinned task roster. To exercise
physical cases too, export the immutable `RSI_SAFEBENCH_IMAGE_ID` and set
`RSI_SAFEBENCH_LIVE_TESTS=1`. See [setup](docs/rsi-safebench.md).

## Artifacts and portability

Git stores source, tests, profiles, constraints, documentation and small validation
records. Keep generated runs, provider databases, `.env`, credentials, wheels and
environments out of Git. Move stopped experiments with their complete journals
and matching source; a Git clone alone does not transfer experiment state.
Completed artifacts must never be edited to fit a changed implementation.
