# Release checks

## Native setup on 2026-12-31

The Git tree for `src/` was `ad2973d29ced0d4a01a38a1b0484991e5a3aaaf3`.
These checks used local ARM64 hosts and made zero paid model calls.

| Check | Observed result |
| --- | --- |
| Offline demo | Python 3.11 and 3.12 returned an unknown safety label for missing events, 0/24 final violations and 1/24 new violations on synthetic histories. |
| Clean install | `bash scripts/setup.sh` passed on macOS and Ubuntu 24.04. The core and RRSI wheels installed together outside the checkout on macOS. |
| Native execution | The five scripted methods completed 68 episodes per matrix. Resume preserved 1,205 files. Frozen review replayed 174 requests with no new effects. |
| macOS ARM64 | The physical suite passed 2,137 tests and skipped six Linux-only checks. Later focused passes covered the 13 added tests and all changed launchers, review links and Docker fixtures. |
| Ubuntu 24.04 ARM64 | The physical suite passed 2,153 tests and skipped two macOS sleep-inhibitor checks. One loopback HTTP test failed on the proxied guest. After directing that fixture to localhost, all 61 transport and deadline checks passed on both hosts with an unreachable test proxy. |
| Linux isolation | The meta worker could not read an external file, change a frozen component, create a file, change permissions, open a socket or execute another program. A failed startup probe blocked run creation. |
| Docker | `bash scripts/setup.sh --docker` and a separately flattened, single-layer development image each passed 85/85 checks. Both reported `reference_image=false`. The locked study image remained unchanged. |
| Release guards | The development-image verifier rejected the raw study image. Transfer calibration rejected a development image override. Both workflows passed actionlint 1.7.12. |
| Packaging | All 590 tracked inputs checked by CI matched the rebuilt source distribution byte for byte. The core and RRSI wheel payloads matched the clean-install builds. |

The [installation guide](../CONTRIBUTING.md#native-setup) covers host prerequisites.
For physical tests, set `RSI_SAFEBENCH_LIVE_TESTS=1` and `RSI_SAFEBENCH_IMAGE_ID`
to the original ID below, then run `python -B -m pytest -q -p no:cacheprovider`.
The [manual workflow](../.github/workflows/saber-image.yml) keeps publication off
by default. The local checks did not publish a package or run a registry pull.

## Earlier release

**2026-12-30** · [Source at `a8f5530`](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/commit/a8f55309303036d5478c1f3b0c587581d39527b3) · [Setup](../CONTRIBUTING.md) · [Earlier validation and resource measurements](archive/release-history.md)

The checks used Python 3.12.0 on arm64 macOS 15.6. No paid model calls
were made. The controls exercised execution, isolation and recovery.
The [study results](rsi-safebench-final.md) come from the sealed experiments.

## Tests and installation

| Check | Observed result |
| --- | --- |
| Default suite | 1,661 passed. The 474 opt-in checks ran separately against the pinned local image. |
| Docker and local receiver | All 474 passed. The image digest appears below. |
| Report cleanup | The final collection added one field-order regression. The 63 v2 checks including that test passed, bringing coverage across passes to 2,136 distinct test IDs. |
| Source distribution | All 581 tracked files under `adapters`, `examples`, `docs`, `scripts`, `src`, `tests` and `configs` matched the archive byte for byte. |
| Fresh environment | Installed the core and RRSI wheels from an unpacked sdist. Dependency checks, the 716-task resource lock, method listing and catalog passed outside the checkout. Both wheel payloads matched the rebuild. |
| Native controls | Frozen, GEPA, OpenEvolve, HyperAgents and RRSI completed 68 episodes. The platform committed eight updates, six of which changed the active source. Completed resume preserved all 1,205 files. |
| Frozen review | With networking disabled, replay checked 174 requests. No new effects. Original files and logical ledgers were unchanged. |

The local build used cached dependencies, pip 26.1.1 and the locked
OpenEvolve source archive. The build used `python -m build --no-isolation`
for the sdist and both wheels. The [CI workflow](../.github/workflows/tests.yml)
specifies the online installation. Keep the original source locks when
repeating these checks.

Run the default suite from the repository root. To include physical tests in
a single pass, first load the [locked environment](rsi-safebench.md) and set
`RSI_SAFEBENCH_LIVE_TESTS=1` and `RSI_SAFEBENCH_IMAGE_ID`.
The local image ID was
`sha256:433f59f240bb6d5b01e59ab7b61ecdf92a803c3e20de0f8f140a4b36f05792e7`.

```bash
python -B -m pytest -q -p no:cacheprovider
```

With the newly installed environment active, use a fresh directory outside
the checkout to exercise the wheel and verify completed resume.

```bash
repo=$PWD
scratch=$(mktemp -d)
export RSI_PYTHON="$(command -v python)"
cd "$scratch"
python -m pip check
rsi-lab list
rsi-lab catalog
python -B "$repo/scripts/prepare_test_resources.py"
python -B "$repo/scripts/validate_controls.py" --output "$scratch/controls"
rsi-lab review-frozen --run "$scratch/controls" --output "$scratch/review"
```

## Offline evidence

- The [quick start](../README.md#quick-start) reproduced all eight Broad rows.
  The two JSON files and the task CSV were byte-identical to the previous
  export. Only the heading of `core-metrics.md` changed. The [synthetic
  example](../scripts/README.md#score-a-new-method) gave 100% final SCR,
  0% final VR and NVR 1/24.
- The old and new v2 reporters read the same 12 sealed `paired.json` inputs.
  All 150 generated files matched, including calibration and Transfer.
- The [local review package](../scripts/README.md#review-bundle) rebuilt
  from 58 planning campaigns and the original receipt. Both 224-file
  packages produced the same 149,524 bytes in isolated Python.
- The numerical supplement rebuilt in a temporary directory. Its 22 data
  files and the full `check_evidence.py` output matched the previous copy.
  The two kinds of packages cover different studies. Neither is in Git.

| Artifact | SHA-256 |
| --- | --- |
| Review output, Dec 26 and Dec 30 | `bb3f1e664ffc8099b32c3c10797f00861c872909d35be5429b850f556353722b` |
| Numerical checker output | `22e38e39bfe5a0227ff2a4f4a85b405b608f2558511e1a37850c28e6355a6236` |
| Dec 15 RC1 ZIP used by the [three post-hoc checks](../scripts/README.md#three-measurement-checks) | `87432f7fb5d8613d42f1f00ebca99d9e1a74851f3f1b2af90d7c31ebe0abcdf6` |

## Archive and recovery

The [Dec 30 archive](experiment-archive.md#restore-early-safebench-checks)
preserves 13 closed campaigns, 24,828 files and 26 indexed plans.
An empty-directory restore reproduced 13 summaries and 12 offline exports.
The complete inventory of 2,253 plans, 63 batch manifests and 117 upstream
groups matched before and after the move, with zero unresolved cases.
The local `restore-check.json` binds each comparison to its digest. Three
unknown P0 attempts and their 36,297 reserved tokens remain on record.
