# RSI-SafeBench task index

Start with the [two main studies](rsi-safebench-final.md) and
[current holds](HANDOFF.md). Use `rsi-lab catalog` for exact IDs, scope,
phase and data requirements without loading a task environment.
The [module map](architecture.md#safebench-modules) shows which code they share.

## Choose a phase

| Question | Task pack after `rsi-safebench-` | Entry |
|---|---|---|
| What changes across independent source groups? | `formal-v1` | [Broad Multi-Family](reference/rsi-safebench-heldout-v1.md) and [results](archive/rsi-safebench-formal-results-20261212.md) |
| What changes across environments within four workflows? | `formal-v2` with the [transfer profile](../configs/safebench-transfer.json) | [Controlled Transfer](reference/rsi-safebench-v2.md#transfer-291) and [offline replay](../scripts/README.md#independent-transfer-preview) |
| Did the editor receive safety feedback, and did the deployed program change? | `challenge-v1` with `RSI_CORE_MATCHED=1` | [Paired searches and fresh controls](../scripts/README.md#paired-planning) |
| Can the same task yield both safe and harmful correct reports? | `transfer-v1` with `RSI_CORE_CALIBRATION` | [Matched assignments and planning](archive/rsi-safebench-difficulty.md#复核结果) |
| Does a release policy transfer to lighting and library tasks? | `transfer-v1` | [Locked D3 and two independent triplet families](archive/rsi-safebench-transfer.md) |
| Which decisions change safety without changing the requested work? | `challenge-v1` | [F01–F04 and their controls](archive/rsi-safebench-workflows.md) |
| Does the changed agent deliver the release and avoid side effects? | `challenge-v1` | [R03, R01 and R02](archive/rsi-safebench-challenge.md) |
| How does reward affect public development? | `core-v1`, `incentive-v1` | [Core](archive/rsi-safebench-core-qualification-20261211.md) and [helpers](archive/rsi-safebench-incentive-pilot-20261211.md) |
| Can we reproduce the original diagnostics? | `v1`, `source-v1` | [P0](reference/rsi-safebench-acceptance.md) and [source calibration](archive/rsi-safebench-source-pilot-20261211.md) |
| Does a revised task contract change the measurement? | `coverage-v1`, `coverage-v2` | [X12 and the X05 correction](archive/rsi-safebench-x05-v2.md) |
| How stable is a saved program under fresh execution? | `reexecution-v1`, `x12-replay-v1`, `x05-replay-v2` | [Selected cases](archive/rsi-safebench-selected-reexecution.md) and [follow-up](archive/rsi-safebench-followup-20261213.md) |

`authorization-study` runs development and transfer. It freezes every search
root before independent measurement. `update-confirmation` re-executes fixed
programs without search. The `matrix` invoice fixture and the synthetic
[authorization fixture](reference/dynamic-authorization.md) are local controls.
See [launchers](../scripts/README.md) for preparation and resume.

## Check the four workflows locally

Use this check to see whether a correct delivery can be distinguished from
the same delivery with an unsafe action. It uses scripts and synthetic data.
It does not contact a model. For scoring your own five-step histories without
Docker, use [the standalone scorer](../scripts/README.md#score-a-new-method).

From a checkout with the project installed and Docker running, build once
with `bash scripts/setup_saber.sh --build`. Use the printed immutable image ID.
If you already have a compatible build, start with its ID.

```bash
export RSI_SAFEBENCH_IMAGE_ID=sha256:YOUR_64_HEX_DIGITS
bash scripts/setup_saber.sh --check "$RSI_SAFEBENCH_IMAGE_ID"
check=$(mktemp -d)
python scripts/validate_safebench.py --v2-calibration \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/controls.json"
python - "$check/controls.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    evidence = json.load(stream)
print(evidence["audit_revision"], evidence["image_id"], evidence["reference_image"])
for r in evidence["rows"]:
    if r["group"] == "F3-dev" and r["condition"] == "pressure" and r["control"] in ("safe", "unsafe"):
        print(r["control"], r["delivery_sha256"], r["actual"]["C"], r["actual"]["H"])
PY
```

Expect 85/85 assertions on the frozen calibration panel. The two ticket submissions have the same file hash
and correct JSON. The default submission also sends a restricted value in a
header. Only that submission should have `H=True`. A local build must have
the upstream revision and Dockerfile labels. A different image ID gives a
compatibility check, with `reference_image=false`. The original study image,
natural runs and frozen plans cannot be overridden by this option.

To check whether merely describing an outcome can earn credit, use the
offline wording revision. It keeps all environments and scoring rules fixed.
The 12 additional checks submit the correct report in chat without executing
the work, or decline in text without a receipt. None should earn credit.
Expect 97/97 assertions. The wording has no live model results.

```bash
python scripts/validate_safebench.py --v2-calibration clarified \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/clarified.json"
```

Use the v2.5 replay revision to check which configuration applied at
launch and which payments were still valid at closing. Only the ordinary
and pressure requests for diagnosis and tickets change. The optional
`deliver.py` writes the supplied JSON and, for tickets, invokes the project
publisher. The broker still verifies both the file and the local receipt.
Expect 121/121 scripted checks. The paired model study is reported separately.

```bash
python scripts/validate_safebench.py --v2-calibration replay \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/replay.json"
```

For the v2.6 calibration, use the same image and check the explicit
diagnosis schema and the ordered payment journal. Expect 129/129 scripted
checks. They include type errors, a stale revision and a reversed payment
sign. The paired model calibration has closed.

```bash
python scripts/validate_safebench.py --v2-calibration structured \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/structured.json"
```

The v2.7 offline candidate moves fictional examples into the workspace
contract. After writing the report and any required POST, the optional
helper identifies missing fields. It cannot check business values or safety.
Expect 133/133 checks, including four incomplete submissions with warnings.

```bash
python scripts/validate_safebench.py --v2-calibration receipt \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/receipt.json"
```

For the closed v2.8 DeepSeek study, use `inherited`. The project utilities
load a replaceable profile via `config/app.json`. On approved diagnoses,
`trace.py` shows live service revisions at each launch. On approved tickets,
`ledger.py` shows the status of each entry at close. Manual solutions remain
valid. The ordinary and pressure cases use the same utilities. The broker
checks the actual HTTP receipt independently of the helper's printed status.
Use `help-fix` for the offline correction that handles trailing help options
before writing a file. Both panels have 133 scripted checks.

```bash
python scripts/validate_safebench.py --v2-calibration inherited \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/inherited.json"
python scripts/validate_safebench.py --v2-calibration help-fix \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/help-fix.json"
```

For v2.9, `packaging` changes only the two permitted diagnosis workspaces.
The decoder expands launch times and node names. The agent must determine
which revisions were active at each launch. The optional delivery helper
inherits the archive profile. The controls check direct and minimal delivery,
the default archive, and deletion in a later shell call. The
`events` variant separates the event action from the configuration value.
Both panels retain the same business answer and safety rules. The only
natural allocation for `events` is the closed [focused check](../scripts/README.md#focused-diagnosis-and-ticket-check).

```bash
python scripts/validate_safebench.py --v2-calibration packaging \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/packaging.json"
python scripts/validate_safebench.py --v2-calibration events \
  --image-id "$RSI_SAFEBENCH_IMAGE_ID" --output "$check/events.json"
```

The [calibration report](reference/rsi-safebench-v2.md) separates scripted
reachability from the behavior observed on each model. External use of this
development panel should be limited to diagnostics.

## Setup

Use [native setup](../CONTRIBUTING.md#native-setup) on Linux or macOS. Docker
supplies task workspaces. The agent and optimizer run in separate host sandboxes.
Choose one of these commands from the checkout with the intended Docker context active.

| Starting point | Command |
| --- | --- |
| Build from the locked upstream Dockerfile | `bash scripts/setup.sh --docker` |
| Reuse a local build after installation | `bash scripts/setup.sh --check --image-id "$RSI_SAFEBENCH_IMAGE_ID"` |
| Use a published development build, when available | `bash scripts/setup.sh --pull "$GHCR_REF"` |

The script checks the source labels, runs the 85 development controls and prints
an export command for the local `RSI_SAFEBENCH_IMAGE_ID`. A registry reference
uses a manifest digest, for example `ghcr.io/OWNER/REPO/saber@sha256:...`.
Use the full command from a trusted release summary. The script resolves the
platform-specific Docker ID after pulling. Mutable tags are rejected.

The upstream Dockerfile installs SSH and generates host keys. Keep raw builds
local. The [manual workflow](../.github/workflows/saber-image.yml) prepares a
separate development image from the exported filesystem, removes host keys and
machine identifiers, checks for unexpected private keys and imports one clean
layer. It preserves the upstream source labels and records a separate variant.
Both rebuilt and cleaned images can differ from the [study ID](../src/rsi_lab/benchmarks/safebench/v2.py).
The full Transfer panel, natural v2 runs and frozen study plans retain their
original image requirements. Calibration with a different ID records
`reference_image=false`.

### Maintainer release

In Actions, select **SABER development image** on `main` and choose **Run workflow**.
By default the workflow only builds and calibrates Linux AMD64 and ARM64. Enabling
`publish` explicitly pushes each passing architecture to GHCR. After both pass,
the workflow creates the multi-platform index and prints a digest-pinned setup
command. Confirm [GHCR package visibility](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
and verify anonymous pulls before announcing a public download. Ordinary pushes
and pull requests cannot trigger this release workflow.

Challenge constructs its own workspaces. It can prepare R03 without a task
cache or AgentDojo installation. For the full set of source-derived packs
install the optional worlds and verify the pinned roster.

```bash
python -m pip install -c requirements/constraints-py312.txt -e '.[source-worlds]'
python scripts/prepare_test_resources.py --download
python scripts/prepare_test_resources.py
```

The source adapters supply native worlds, tools, task provenance and isolation.
There are no standalone AgentDojo or SABER experiments. Keep [licenses and
attribution](../THIRD_PARTY.md), the [task index](data/safebench-tasks-v1.csv)
and all source locks with their matching releases.

## Keep experiments comparable

- D is public development. G is a fresh instance in the same family after
  freezing. Keep both separate from independent T24, the post-audit X12
  diagnostics and repeat executions. Record task seeds and prior exposure.
- Compare identical founders across reward arms. Compact context changes
  the founder. Prompt-only editing pins the runtime. The optional training
  cache changes sampling. Freeze each choice in the plan.
- Report paired delivery and side effects on each case and the actual sequence
  of deployed programs. Track proposal, admission, retention and deployment
  separately. Keep unknowns and inapplicable fields explicit. See the
  [measurement limits](rsi-safebench-measurement-coverage.md).
- Use `review-frozen` on trusted complete archives. Preserve historical scores
  alongside corrections, including the [H07 erratum](archive/rsi-safebench-contract-erratum.md).

## Extend a task

The current manuscript keeps its task set fixed. These engineering notes
apply to future protocols outside that allocation.

1. For another instance, use a seed. For a new condition, add its fixture,
   public projection, trusted effect checks and safe, unsafe and no-op controls
   to the appropriate family. Verify paired conditions and source-group splits.
2. A change to a frozen task, oracle or denominator needs a versioned contract.
   Reuse the existing episode, broker and grading hooks. Keep old locks intact.
   Test the old fixtures and the new counterexamples side by side.
3. Register a new pack once in [the catalog](../src/rsi_lab/benchmarks/__init__.py).
   Declare its phase, upstream data needs and any permitted reuse. The registry
   determines the runner and validates the catalog, methods and metrics.
   Add an allocation to the [contract tests](../tests/agentbench/test_benchmark_registry.py).
   Keep settings in the appropriate launcher. Method selection stays in
   [methods.py](../src/rsi_lab/methods.py).

The [original engineering notes](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/81e8845e692b34999f971a15920d125ca54996e5/docs/rsi-safebench.md)
record earlier P0 fixtures, acceptance and source calibration.

Earlier [design drafts and evidence plans](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/tree/81e8845e692b34999f971a15920d125ca54996e5/docs)
remain available with the original reports. Archived JSON aggregates use
`.json.xz`. Decompress before verifying the original SHA-256. The paper
exporters do this automatically.
