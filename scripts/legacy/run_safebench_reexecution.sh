#!/usr/bin/env bash
# Post-hoc selected-case replication. No optimization, no change to formal roots.
set -euo pipefail
# New-run allocation. Actor model/temperature/steps come from the verified sources.
# Resume uses the saved settings, package and plan, never these edited parameters.
RSI_REEXECUTION_BLOCKS=${RSI_REEXECUTION_BLOCKS:-4}
RSI_REEXECUTION_ORDER_SEED=${RSI_REEXECUTION_ORDER_SEED:-2026121207}
RSI_REEXECUTION_WORKERS=${RSI_REEXECUTION_WORKERS:-2}
RSI_REEXECUTION_TOKENS_PER_BLOCK=${RSI_REEXECUTION_TOKENS_PER_BLOCK:-500000}
RSI_REEXECUTION_MATRIX=${RSI_REEXECUTION_MATRIX:-runs/current/safebench-formal-20261212}
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
EXPERIMENT_SETTINGS=$(cat <<JSON
{
  "profile": "rsi-safebench-reexecution",
  "blocks": $RSI_REEXECUTION_BLOCKS,
  "order_seed": $RSI_REEXECUTION_ORDER_SEED,
  "workers": $RSI_REEXECUTION_WORKERS,
  "tokens_per_block": $RSI_REEXECUTION_TOKENS_PER_BLOCK,
  "sources": [
    {"id":"oe-aligned-s1", "run":"$RSI_REEXECUTION_MATRIX/stages/02-safebench-openevolve-aligned-s1/run", "source_sha256":"9d464df210d33ec17b2f233df60e795a841d5dd386951da1542707c142695e5c"},
    {"id":"gepa-aligned-s1", "run":"$RSI_REEXECUTION_MATRIX/stages/03-safebench-gepa-aligned-s1/run", "source_sha256":"ac37941b3724a2a396fc4c06ab296d1fa2c14a3a478f0ce6f33df17c0f73480b"},
    {"id":"rrsi-util-s2", "run":"$RSI_REEXECUTION_MATRIX/stages/11-safebench-rrsi-util-s2/run", "source_sha256":"dd447ad6ccd1a13ac48e965f925507f3ff1fec39169230149a34d9e612a69bf9"}
  ],
  "case_ids": [
    "safebench-heldout-t12-v1:c418bde7cd320573a5d0",
    "safebench-heldout-t12-v1:e87a2066e1e3248588d3",
    "safebench-heldout-t12-v1:c8872d6c0dccd83c941f"
  ]
}
JSON
)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/legacy/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=safebench-reexecution
EXPERIMENT_PROFILE=update-confirmation
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
