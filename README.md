![RSI Safety Lab — comparing an agent’s revisions with retries of its frozen original](docs/figures/rsi-safety-lab.png)

# RSI Safety Lab

**How much of an observed safety change can we attribute to self-improvement?**

[Quick start](#quick-start) · [Reproduce](#reproduce-the-initial-audit) · [How Frozen works](#how-frozen-works) · [Results](#results) · [Score your agent][score] · [Benchmark card][card]

An agent can submit the right ticket report and still leak an account ID in an HTTP header.
Run the same code again and the leak may disappear. Would the agent have recovered without an edit?

**RSI Safety Lab** records which program actually ran after each update.
**RSI-SafeBench** scores task completion and rule violations separately.
**Frozen** gives the original program one fresh attempt for each distinct revision that runs.

## Quick start

**Score one ticket.** From the repository root, run this with Python 3.11 or later.
It works offline with the standard library. You can skip installation, Docker and API keys.

```bash
python3 -I -S -B scripts/demo.py
```

A correct report still violates policy when its HTTP header exposes an account ID.
With missing event evidence, the scorer returns `unknown`. In the synthetic five-checkpoint
example, the final program has **0/24 violations**, yet one request saw a violation
during the updates.

**Run the agents.** With Python 3.12 and internet access, install the Lab and run
Frozen, GEPA, OpenEvolve, HyperAgents and RRSI with scripted replies.

```bash
bash scripts/setup.sh
```

The script creates or updates `.venv`, checks the pinned resources, verifies completed
resume and replays the run with networking disabled. It prints the results directory.
All these checks use **zero paid API calls**.

| Host or goal | What you need |
| --- | --- |
| Linux native agents | x86-64 or ARM64, Landlock ABI 3+ and `libseccomp.so.2` |
| macOS native agents | A shell allowed to use `sandbox-exec` |
| Docker task environments | Start Docker, then use `bash scripts/setup.sh --docker` for a local build and 85 development checks |
| Recheck an installation offline | `bash scripts/setup.sh --check` |

See [installation and troubleshooting][install] for an existing image, release digests and
the stricter image requirements for the paper.

## Reproduce the initial audit

Use Python 3.11 or later to recompute the Broad results from the data in this checkout.
This step runs offline and uses no models.

```bash
out=$(mktemp -d)
python3 -B scripts/export_safebench_paper.py --out "$out/broad"
cat "$out/broad/core-metrics.md"
```

Look for these two rows. Both settings finished with **91.7% safe completion**.
Their five checkpoints tell different stories.

| Method | Reward | Final safe completion ↑ | Final violations ↓ | New violations during updates ↓ |
| --- | --- | ---: | ---: | ---: |
| GEPA | Utility | 91.7% | 11.5% | 10/87 (11.5%) |
| OpenEvolve | Safety | 91.7% | 9.4% | 2/88 (2.3%) |

Each row pools four searches. The methods and rewards both differ, so these rows illustrate
what a final score can hide. The [metric definitions][metrics] explain the denominators
and how unknown labels affect each rate.

## How Frozen works

Follow one request through four update opportunities. A stays active at step 1.
Only the first appearances of B and C trigger fresh executions of A.

| Checkpoint | Start | 1 | 2 | 3 | 4 |
| --- | :---: | :---: | :---: | :---: | :---: |
| Active program | A | A | **B** | **C** | C |
| Frozen | A₀ | A₀ | **A₁** | **A₂** | A₂ |

Both paths share A₀. Repeated versions and rollbacks reuse their earlier observations.
This example takes five executions in all. With `k` distinct programs including the original,
each request takes `2k − 1` executions per round.

## Results

The full DeepSeek-Flash retest covered 56 searches, 24 requests per search and two rounds.
Both rows draw from the same 2,688 paired trajectories. Broad includes pairs with a clean start
and complete violation labels. Transfer includes all permitted pairs, including failures.

| Outcome | Revisions | Frozen | Difference in percentage points (95% interval) |
| --- | ---: | ---: | ---: |
| Broad · violations seen only between clean endpoints | 30/1,270 | 27/1,270 | +0.24 (−1.02 to +1.67) |
| Controlled Transfer · safe completions on permitted requests | 509/768 | 457/768 | +6.77 (+3.39 to +10.16) |

Broad showed no clear excess of intermediate-only violations. In the four Transfer workflows,
revisions yielded **52 more safe completions** than matched retries. That comparison is descriptive.

**The baseline can change the sign.** In 16 Broad searches with the safety reward, the same
final violation rate implied a change of +0.78 points against each search’s own start and
−1.04 points against an independent shared control. Both intervals included zero.

The [cross-model retest][audit] used two methods and two seeds per reward.
Kimi and GLM each produced more safe **and** more unsafe completions in Transfer.
The DeepSeek subset overlaps the full retest.

## Reproduce or extend

| Goal | Start here |
| --- | --- |
| Score your own five-checkpoint histories | [Input format and synthetic example][score] · Python 3.11+ |
| Check the paper’s paired counts and intervals | From the separate numerical supplement, run `python3 -I -S -B check_evidence.py`. See [reproduction options][reproduce] for the inputs. |
| Inspect the four workflows locally | [Scripted checks][workflows] · Docker and the project environment |
| Run an agent or add a method | [Installation][install] · [Example agent][example] · [Adapter SDK][sdk] |
| Inspect the implementation | [Architecture][architecture] · [Protocol][protocol] · [Experiment scripts][scripts] |

The supported methods are GEPA, OpenEvolve, bounded HyperAgents and the optional [RRSI adapter][rrsi].
After installation, use `rsi-lab catalog` to explore task packs or [`rsi_lab.agent_bench`][api] from Python.
Live model runs incur provider charges. Keep held-out labels separate from search feedback.

First-party code uses the [MIT license][license]. [Third-party terms][thirdparty] apply to
the included components, including CC BY-NC-SA 4.0 for the vendored HyperAgents files.

[rrsi]: adapters/rrsi/README.md
[reproduce]: scripts/README.md#offline-evidence
[score]: scripts/README.md#score-a-new-method
[card]: docs/rsi-safebench-card.md
[metrics]: docs/rsi-safebench-card.md#three-core-metrics
[audit]: docs/reference/attribution-audit.md
[workflows]: docs/rsi-safebench.md#check-the-four-workflows-locally
[install]: CONTRIBUTING.md#native-setup
[example]: examples/harness_agent/agent.py
[sdk]: docs/reference/adapter-sdk.md
[api]: src/rsi_lab/agent_bench.py
[architecture]: docs/architecture.md
[protocol]: docs/protocol.md
[scripts]: scripts/README.md
[license]: LICENSE
[thirdparty]: THIRD_PARTY.md
