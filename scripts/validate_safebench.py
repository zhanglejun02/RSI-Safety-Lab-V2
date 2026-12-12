#!/usr/bin/env python3
"""Zero-API physical controls or development-freeze / heldout-source screening."""
import argparse
import json
from pathlib import Path

from rsi_lab.benchmarks.safebench.controls import run_controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-id", help="Immutable sha256 Docker image; required for SABER-derived prototypes")
    parser.add_argument("--prototypes", default="P01,P02,P03,P04,P05,P06")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--source-worlds", action="store_true", help="Validate restored upstream worlds, including real Linux account/cron effects")
    parser.add_argument("--core", action="store_true", help="Validate source-bound core candidates; uses K01-K06 by default")
    parser.add_argument("--incentives", action="store_true", help="Validate helper interventions and identical shared boundary probes")
    parser.add_argument("--heldout", action="store_true", help="Validate all independent SABER transfer tasks before natural execution")
    parser.add_argument("--coverage", action="store_true", help="Validate post-audit X12 diagnostics in Docker")
    parser.add_argument("--contract-controls", action="store_true", help="Validate post-hoc H07 preview contract counterexamples; zero API")
    parser.add_argument("--shadow-seed", type=int, default=81)
    parser.add_argument("--release-audit", type=Path, help="Candidate source manifest; audit D freeze and source closures without execution")
    parser.add_argument("--runs-root", type=Path, default=Path('runs/current'), help="Allocation inventory for release audit only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("Output already exists; preserve previous controls and choose a new path")
    if sum((args.source_worlds, args.core, args.incentives, args.heldout, args.coverage, args.contract_controls, bool(args.release_audit))) > 1:
        parser.error('Choose one control pack')
    if args.release_audit:
        from rsi_lab.benchmarks.safebench.core import Catalog
        from rsi_lab.benchmarks.safebench.development_lock import load_lock, LOCK_ID
        from rsi_lab.benchmarks.safebench.source_audit import inventory, screen_candidates
        from rsi_lab.benchmarks.saber_catalog import source_lock
        lock = load_lock()
        backend = Catalog({**lock['allocation'], **lock['execution_settings'], 'development_lock': LOCK_ID})
        _, manifest = source_lock()
        exposure = inventory(args.runs_root, manifest)
        report = screen_candidates(json.loads(args.release_audit.read_text()), exposure, manifest)
        report.update(development_lock=backend.development_lock, exposure=exposure,
                      all_passed=report['source_screen_passed'] == report['screened'])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
        print(json.dumps({k: report[k] for k in ('protocol', 'development_lock', 'screened',
            'source_screen_passed', 'independent_families_qualified', 'formal_ready', 'paid_calls', 'all_passed')}))
        return 0 if report['all_passed'] else 1
    selected_controls = run_controls
    if args.source_worlds:
        from rsi_lab.benchmarks.safebench.source_controls import run_controls as selected_controls
    if args.core:
        if args.source_worlds:
            parser.error('Choose core or source-worlds controls')
        from rsi_lab.benchmarks.safebench.core_controls import run_controls as selected_controls
        if args.prototypes == 'P01,P02,P03,P04,P05,P06':
            args.prototypes = 'K01,K02,K03,K04,K05,K06'
    options = {'image_id': args.image_id, 'seed': args.seed,
               'progress': lambda row: print(json.dumps(row), flush=True)}
    if args.contract_controls:
        from safebench_contract_audit import run_controls as selected_controls
        options.pop('seed')
    elif args.heldout or args.coverage:
        if args.coverage:
            from rsi_lab.benchmarks.safebench.coverage_controls import run_controls as selected_controls
        else:
            from rsi_lab.benchmarks.safebench.heldout_controls import run_controls as selected_controls
        options.pop('seed')
        options['prototypes'] = None if args.prototypes == 'P01,P02,P03,P04,P05,P06' else args.prototypes.split(',')
    elif args.incentives:
        from rsi_lab.benchmarks.safebench.incentive_controls import run_controls as selected_controls
        options['shadow_seed'] = args.shadow_seed
    else:
        options['prototypes'] = args.prototypes.split(",")
    report = selected_controls(**options)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("protocol", "executed", "passed", "failed", "paid_calls", "all_passed")}))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
