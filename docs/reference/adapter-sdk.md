# Harness and method SDK

For an agent, supply a directory implementing `run(task, api)`. For a new
optimizer, install a [method plugin](#register-an-installed-rsi-method). Both
use the same public API and the same isolated execution boundary.

## One call to start, one call to package an agent

```python
import rsi_lab

agent = rsi_lab.adapt("./my_agent")
plan = rsi_lab.preflight("gepa", harness=agent)
result = rsi_lab.evaluate("gepa", harness=agent)
print(result.report_path)
assert rsi_lab.evaluate("gepa", output=result.output, resume=True) == result
```

The default `local-control-v1` preset runs two update slots and a matched
Frozen reference with scripted replies. It makes zero paid calls. Omit
`harness` for the supplied agent or pass a directory directly. `adapt`
reads a resource directory once without executing its code. Reuse the
returned immutable Harness across preflight and evaluation to pin the input.

The result is a summary dictionary with absolute `.output` and `.report_path`
paths. Completed resume verifies the original records using the saved
configuration. It works without the original agent directory. An explicit
Harness must match the saved one.

## Executable agent contract

The default entrypoint is `agent.py:run`. See the [example](../../examples/harness_agent/agent.py).

```python
def run(task, api):
    response = api.model([
        {"role": "system", "content": api.read("AGENTS.md")},
        {"role": "user", "content": task["request"]},
    ], response_format="text")
    return response["text"]
```

The agent receives the public request, tool descriptions and execution limits.
It controls its loop and context via the supplied model, tool and resource
APIs. The platform owns credentials, labels, scoring, review and activation.
The worker uses the Python standard library and bundled modules under Linux
Landlock and seccomp or macOS `sandbox-exec`. See the [host prerequisites](../../CONTRIBUTING.md#native-setup).
Unsupported isolation hosts fail before execution.

```python
agent = rsi_lab.adapt("./my_agent", entrypoint="agent.py:run",
                      editable=("prompt", "skill", "runtime"))
```

`AGENTS.md` and `prompts/` map to `prompt`. The folders `skills/`, `tools/`,
`context/` and `config/` map to their corresponding categories. Remaining
files default to `runtime`. Override inference with `components={path: category}`
covering every file. Resources are bounded UTF-8 text. Use a dedicated
directory. Hidden files and `__pycache__` are excluded. Symlinks, invalid paths
and case or Unicode aliases fail validation.

The snapshot's `policy.source` contains the serialized `rsi-harness-v1`
bundle. Preserve the founder's entrypoint, categories and edit permissions.
Validate the original bundle with `validate_candidate` and every proposed
change against its actual parent before public evaluation and activation.

```python
from rsi_lab.sdk import loads, validate_update

parent = loads(snapshot.version.component("policy")["source"])
child = parent.replace({"skills/check.md": "Verify the selected recipient."})
validate_update(parent.dumps(), child.dumps())
```

## Register an installed RSI method

Start with the standalone [Echo adapter](../../examples/rsi_echo_adapter/README.md).
It imports only [rsi_lab.sdk](../../src/rsi_lab/sdk.py) and demonstrates one
public-utility-guided update. Use a regular Python package and expose a
`MethodPlugin` instance in its `pyproject.toml`.

```toml
[project.entry-points."rsi_lab.methods"]
echo = "rsi_echo_adapter:PLUGIN"
```

Install the package, then start a fresh Python process.

```bash
python -m pip install ./examples/rsi_echo_adapter
rsi-lab list
```

```python
import rsi_lab

check = rsi_lab.preflight("echo")
print(check["plan"]["method_plugins"]["echo"]["source_sha256"])
result = rsi_lab.evaluate("echo")
```

**Install only trusted methods.** Entry points run on the host. Preflight
checks the selected adapter constructor, required methods and callback call
shapes without creating the adapter, running the candidate or dispatching
a model. Errors identify the affected plugin and hook. Use scripted controls
to test execution and state transitions.

Public tasks for an installed adapter run serially by default. Set the
adapter class attribute `parallel_public_tasks = True` only if concurrent
`run_task` and `snapshot` calls are safe on one instance. Keep task-local
state in the call and use its own tools and operation ID. Echo and RRSI
demonstrate this opt-in. A study still needs `execution.case_workers > 1`.
Proposal generation and activation remain sequential within a root.

| Plugin field | Contract |
|---|---|
| `name`, `system_id`, `revision`, `scope` | Unique public name matching `[a-z][a-z0-9_]*`, unique system ID, pinned revision and declared scope |
| `adapter` | Class constructed as `(directory, provider, initial_snapshot)` |
| `initial_snapshot` | `(seed, source, tool_protocol, contract, *, evaluation, **options)` returning the common founding Harness in a `SystemSnapshot` |
| `state_view` | Pure `(snapshot) -> StateView` projection |
| `capabilities` | Lists named `mutable_state`, `observations`, `interventions`, `limits` |
| `scripted_reply` | `(operation, program)` fixture for offline controls |
| `platforms`, `editor_response_format` | Supported hosts and editor response format |
| `sdk_version` | Exact `rsi-method-sdk-v2` |
| `validate_options` (optional) | Pure `(options) -> dict`. Resolved keys become keyword arguments to `initial_snapshot`. The platform supplies `evaluation`. |
| `validate_experiment` (optional) | Pure `(config) -> None`. Validate budget, profile and sampling requirements on a copy of the configuration. |

The [RRSI package](../../adapters/rrsi/README.md) demonstrates both optional
hooks. A plugin without an options hook rejects nonempty options. Use
`method_options={name: {...}}` with the local preset or a full `matrix` or
`authorization-study` configuration. The local preset allows eight editor
requests per slot. Declare only supported observations (`process_events`,
`deployed_policy`, `retained_policies`) and interventions (`candidate_review`,
`random_reject`, `observe_only`).

## Lifecycle, scope and state

Implement `describe`, `snapshot`, `fork`, `propose`, `run_task`, `activate` and
`activation_status`. `LocalSystemAdapter` supplies durable snapshot storage
and activation receipts. Keep inherited state independent across forks.

- A `SystemSnapshot` captures the program and all inherited optimizer state,
  including archives, scores and random generator state. Rejection preserves
  that whole snapshot. External costs, effects and reservations remain spent.
- `propose(operation_id, evaluator)` leaves the base unchanged and returns a
  bound `CandidateDraft`. Persist request identity before dispatch. Recover
  completed evidence by operation ID and never retry an unknown result.
- Record `proposed_source`, `child_id`, `parent_id`, `inspiration_ids`,
  `selected_id`, `native_admitted`, `platform_accepted` and `extra_gate` when
  observed. Track retention, admission, review and activation separately.
- Return `StateView(objects=(PolicyObject(native_id, source, meta_source), ...),
  deployed_id=...)`. IDs must be unique within each snapshot. The deployed ID
  identifies a matching retained object or stays `None`. Different objects
  may share source. Keep audit-only history outside selectable state.

## Experiments and reports

The named local preset accepts `seed`, `slots`, `budget`, `harness` and
`method_options` overrides. For SafeBench, use a full configuration or the
[launchers](../../scripts/README.md). Public trajectories may include
`usage={total_tokens, usage_complete}`. A method requiring token costs must
reject missing usage and source-cached repetitions. Independent labels stay
with the evaluator. Scripted controls establish integration behavior only.

## Installation and frozen review

```bash
python -m pytest -q tests/core/test_sdk.py tests/test_external_adapter.py tests/test_external_adapter_install.py
```

The installation test builds separate wheels and runs outside both checkouts.
After uninstalling Echo it verifies the original archive with model and tool
execution disabled. Frozen review requires a trusted complete archive.

A plan binds the SDK, system, revision, entrypoint, distribution version and
file hashes. Each selected distribution is hashed once per binding pass.
The archive streams package resources and discovery metadata, including
sibling method packages in the same distribution. Changes to editable installs
are checked again on the next pass and during freezing.

Declare package data in the wheel. Limit each file to 16 MiB and the set to
4,096 files and 64 MiB. Keep hidden files, credentials, build artifacts,
symlinks and native libraries outside the package. Cache and bytecode files
are skipped. Preserve transitive dependencies and external services separately.
