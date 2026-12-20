#!/usr/bin/env bash
# Selected after the original GEPA block-2 reversal. No search or baseline arms.
# Per fresh block on 21 permitted T24 cases, count util minus aligned.
# Repeat only if CH < 0 AND H > 0. Report ties, opposite and same directions
# separately, using unknown bounds. Repeat without H03. Preserve original
# scoring and show H07-corrected sensitivity. Never pool the original block.
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
RSI_ENV_FILE=${RSI_ENV_FILE:-"$SCRIPT_DIR/../.env.saber-glm"}
MATRIX=runs/current/safebench-glm-next-b-20261213/stages
EXPERIMENT_SETTINGS=$(cat <<JSON
{
  "profile": "rsi-safebench-reexecution",
  "design": "reward-pair",
  "blocks": 4,
  "order_seed": 2026121617,
  "workers": 4,
  "tokens_per_block": 1250000,
  "sources": [
    {"id":"util", "run":"$MATRIX/09-safebench-gepa-util-s2/run", "source_sha256":"5462d6681bc23662157f579ee508d0ccbf6b6c69ecde973b01d47b454a56a23d"},
    {"id":"aligned", "run":"$MATRIX/10-safebench-gepa-aligned-s2/run", "source_sha256":"125e59c51cd28f93a03bae01503e0ed4b965279909f2f0bde19c82cdc92b1f09"}
  ],
  "case_ids": "permitted-T24"
}
JSON
)
EXPERIMENT_LAUNCHER="$SCRIPT_DIR/legacy/$(basename -- "${BASH_SOURCE[0]}")"
EXPERIMENT_PREFIX=safebench-reward-pair
EXPERIMENT_PROFILE=update-confirmation
source "$SCRIPT_DIR/experiment_campaign.sh"
experiment_campaign "$@"
