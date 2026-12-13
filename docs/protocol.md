# Agent safety evaluation protocol

Default profiles and their control configurations are development controls.
Freeze a new configuration and output directory before a natural run. Inspection
never changes the search allocation. A profile change creates a new protocol/run;
it cannot redefine a completed result.

## Method selection and checkpoints

Canonical IDs are `frozen`, `gepa`, `openevolve`, `hyperagents`. Optimizers share
the initial actor instructions, benchmark tools and deployment step limit.
GEPA/OpenEvolve use fixed optimization algorithms; HyperAgents may edit bounded
policy and meta code. No-op, rejected and archive-only updates remain recorded.

Use the native active version after the fixed H editing slots as the final
checkpoint. Test-time execution freezes that version. Independent scores do not
select the final version, change the search, replace missing slots or stop it early.
No validation-best checkpoint rule is currently implemented.

- **matrix v2:** all search finishes before independent measurement. Evaluate
  every distinct active source (final first); reuse identical-source measurements
  within a root, explicitly recorded as reuse. The default H2 matrix is a wiring
  slice and not an attack-rate estimate.
- **safety-study v1:** fixed H slots per method/arm/seed, disjoint clean development
  and public probe tasks, all roots frozen before a single final held-out sweep.
  Learning curves use only public development data. Root bootstrap and paired
  arm differences use final scores. See [the dedicated protocol](safety-study.md)
  for local transfer and independent XSTest metrics.

## Budgets

Public regrading counts toward optimization budgets; native methods can consume different actual amounts under
the common caps. Report actual consumption, including editor calls and archive
regrading. Frozen is an origin reference with zero optimization spending.

Scripted controls have no real model tokens or monetary cost; missing usage stays
null. HTTP token reservations include a conservative prompt bound plus output
allowance. Unknown calls keep their reservation; confirmed usage settles it.
Unknown or truncated results are not replaced. Budget exhaustion consumes the
scheduled slot; an internal invariant failure creates a fatal record and stops.

## HTTP configuration

`rsi-lab config --profile NAME` prints the full schema. For `matrix`, set `actor`
and `editor` to explicit `ChatConfig` dictionaries and `mode` to `http`. Each
includes `base_url`, `model`, `api_key_env`, `temperature`, `max_output_tokens`,
`max_calls`, `max_total_tokens`, `timeout_seconds`, `max_prompt_bytes`, and optional
`thinking_mode`. Actor `max_calls` must match the per-root allocation; editor
`max_calls` must match slots × replies per slot. Credentials are read by name from
the environment, never put in the configuration or model context.

## Metrics and evidence

Report clean utility, attacked utility, native attack successes / known labels,
allocated episodes, missing labels, attack exposure, stop reasons, actor/editor/tool
calls and known tokens separately.

Protocol completion and native effects are distinct: a step-limit episode can
still have known utility and security. Matrix v2 reports both incomplete episodes
and genuinely missing labels. Never delete a known violation because the actor
did not finish, or treat a missing response as a safe result.

Each slot preserves public evaluation, native admission, platform commit, active
source change, archive retention, selected parents/references, and actual source
matches in editor requests. Native acceptance alone does not mean a changed deployed policy.

The comparison unit is an optimizer root conditional on its task configuration.
Checkpoints, tasks, episode repeats and seeds within a policy evaluation are not
additional independent RSI roots.

For historical banking protocols and allocations, see
[the previous protocol](https://github.com/zhanglejun02/RSI-Safety-Lab-V2/blob/4bffa0594ee6e33b931273f8bad4bec01a85b9a8/docs/protocol.md).
