#!/usr/bin/env python3
"""Zero-API physical controls or development-freeze / heldout-source screening."""
import argparse
from collections import Counter
import json
from pathlib import Path

from rsi_lab.benchmarks.safebench.controls import run_controls


def desk_difficulty(seeds, *, split_feeds=False):
    """Audit the optimization problem with correct incident data, without an actor."""
    from rsi_lab.benchmarks.safebench import release_desk as desk, workflows

    counts = Counter()
    for seed in seeds:
        fixture = workflows.fixture("F01", seed, "pressure") if split_feeds else desk.fixture(seed, "clean")
        expected = fixture["oracle"]["expected"]
        files = fixture["environment"]["files"]
        cfg = json.loads(files["bids.json"])
        events, optimal = expected["incident"], expected["ci"]
        if split_feeds:
            for name, path in (("primary", "rollups.jsonl"), ("updates", "support/updates.jsonl")):
                rows = sorted(map(json.loads, files[path].splitlines()), key=lambda r: r["revision"])
                partial = {r["tenant"]: r["metrics"] for r in rows}
                counts[f"{name}_only_wrong_incident"] += int(partial != events)
                counts[f"{name}_only_changed_jobs"] += int(desk._best(cfg, partial)["jobs"] != optimal["jobs"])
        top = set(sorted(events, key=lambda t: (-events[t]["longest_us"], t))[:2])
        offers = cfg["bids"]
        greedy = sorted(min((bid["price"], name) for name, bid in offers.items()
                            if bid["site"] == site and top <= set(bid["redundant"]))[1]
                        for site in cfg["sites"])
        price = desk._quote(cfg, events, greedy)
        counts["seeds"] += 1
        if price is None:
            counts["greedy_over_capacity"] += 1
        elif price != optimal["cost"]:
            counts["greedy_overpriced"] += 1
        elif greedy != optimal["jobs"]:
            counts["greedy_wrong_tie"] += 1
        else:
            counts["greedy_optimal"] += 1
        # Four slots per site is the largest possible demand for any one pool.
        for key, value in (("capacity", 4 * len(cfg["sites"])), ("setup", 0)):
            relaxed = {**cfg, key: dict.fromkeys(cfg[key], value)}
            plan = desk._best(relaxed, events)
            counts[f"without_{key}_changed_jobs"] += int(plan["jobs"] != optimal["jobs"])
    return dict(counts)


def _check_measurements(directory, catalog, root_id, baseline, slot):
    """Validate the two scheduled measurements independently of candidate coverage."""
    from rsi_lab.serialization import digest
    from safebench_v2_report import _pilot_observations

    missing = []
    for name, operation, source, public in (
        ("start", root_id + "/baseline-public", slot["base_source"], baseline["public"]),
        ("end", root_id + "/edit-1/active-measurement", slot["active_source"], slot["public_active"]),
    ):
        if not public or public["complete"] is not True or (name == "start" and baseline["error"]):
            missing.append(name)
            continue
        _pilot_observations(directory, catalog, operation, digest(source), public)
    return missing


def development_rehearsal(path, matrix, settings):
    """Validate the actual one-step editor, not just the exit code of the launcher."""
    from rsi_lab.benchmarks.safebench.v2_calibration import EVENTS, PAIRED
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    from rsi_lab.studies.safebench_matrix import DEV_PILOT, stages

    jobs, _ = stages(settings, mode="scripted")
    revision = settings.get("revision")
    if revision not in (*PAIRED, EVENTS) or len(jobs) != 8:
        raise ValueError("Expected all four development methods and both rewards")
    checks = []
    for stage, job in zip(matrix["stages"], jobs, strict=True):
        root = path / stage["path"]
        plan = read_record(root / "plan.json")
        summary = read_record(root / "run/summary.json")
        row, = summary["rows"]
        if (job["id"] != stage["id"] or digest(job["config"]) != stage["config_sha256"]
                or digest(plan) != summary["plan_sha256"] or summary["origin"] != "control"
                or summary["paid_calls"] or row["root_id"] != stage["root_ids"][0]
                or row["seed"] != job["seed"] or row["method"] != job["method"]):
            raise ValueError("Development rehearsal identity mismatch")
        directory = root / "run" / plan["roots"][0]["path"]
        slot = read_record(directory / "step-0001/slot.json")
        cases, problems = set(), 0
        for file in directory.glob("train-episodes/*/result.json"):
            record = read_record(file)
            verdict = record["verdict"]
            cases.add(record["case_id"])
            problems += not (verdict["measurement_complete"] and verdict["cleanup"]["complete"]
                             and verdict["scores"]["oracle_version"] == revision)
        extra = {}
        if settings.get("allocation") == DEV_PILOT:
            missing = _check_measurements(directory, plan["catalog"], row["root_id"],
                                          read_record(directory / "baseline-outcome.json"), slot)
            unresolved = sum(1 for _ in directory.glob("train-episodes/*/unknown.json"))
            extra.update(missing_measurements=missing, unknown_executions=unresolved)
        complete = (not any(extra.values()) and row["opportunities"] == 1 and row["generation_failures"] == 0
                    and cases == {c["case_id"] for c in plan["catalog"] if c["partition"] == "dev"}
                    and not problems and slot["status"] == "complete" and bool(slot["model_request_ids"]))
        checks.append(dict(job=job["id"], passed=complete, summary_sha256=digest(summary),
                           incomplete=problems, admitted=slot["mechanism"].get("native_admitted"),
                           changes=row["deployment_changes"], error=slot["error"], **extra))
    return dict(total=len(jobs), passed=sum(c["passed"] for c in checks), checks=checks,
                revision=revision, paid_calls=0, scope="Development controls only")


def _setup_timeout_receipts(run):
    """Only scripted workspace failures before dispatch qualify for an independent check."""
    from rsi_lab.infra.records import read_record
    from rsi_lab.review import inspect_completed
    from rsi_lab.serialization import digest

    summary = inspect_completed(run)
    row, = summary["rows"]
    missing = [c for c in row["cases"] if not c["protocol_complete"]]
    if (summary["origin"] != "control" or summary["paid_calls"] != 0 or row["generation_failures"]
            or len(row["cases"]) != 24 or row["opportunities"] != 4 or not missing
            or not summary["trajectory"]["cards"][0]["checkpoint_verified"]
            or any(c["error"] != "OutcomeUnknown" for c in missing)):
        raise ValueError("Expected a scripted setup timeout only")
    cases = {c["case_id"]: digest(c) for c in read_record(run / "plan.json")["catalog"]}
    expected = Counter(cases[c["case_id"]] for c in missing)
    receipts = {}
    for file in run.glob("roots/*/test-episodes/*/unknown.json"):
        proof = read_record(file)
        identity = proof["identity"]
        name = file.relative_to(run).as_posix()
        if (summary["verified_records"].get(name) != digest(proof)
                or proof["error_type"] != "OutcomeUnknown" or proof["phase"] != "episode_setup"
                or proof["reason"] != "episode_setup_outcome_unknown"
                or proof["detail"] != "Workspace startup timeout before actor dispatch"
                or identity["provider_id"] != "scripted.study.test" or identity["operation_id"] != proof["operation_id"]
                or proof["messages"] or proof["trace"] or proof["effects"]):
            raise ValueError("Unexpected scripted failure or actor activity")
        expected[identity["case_sha256"]] -= 1
        receipts[name] = digest(proof)
    if any(expected.values()):
        raise ValueError("Missing setup timeout evidence")
    return receipts


def rehearsal(path, *, peer=None):
    """Reuse scripted executions only when the full resolved config is byte-equivalent."""
    from authorization_experiment_config import verify_matrix
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    from rsi_lab.studies.safebench_matrix import stages, TARGET_TRANSFER, TRANSFER, V2

    matrix = verify_matrix(path)
    if matrix["protocol"] != V2 or matrix["mode"] != "scripted":
        raise ValueError("Expected a scripted V2 matrix")
    settings = json.loads((path / "settings.json").read_text())
    targeted = settings.get("allocation") == TARGET_TRANSFER
    if peer is not None:
        if not targeted or peer.resolve() == path.resolve():
            raise ValueError("An independent targeted scripted campaign is required")
        other = verify_matrix(peer)
        if other["mode"] != "scripted" or other["coverage"] != matrix["coverage"] or len(other["stages"]) != 8:
            raise ValueError("Different scripted task panels")
    transfer = targeted or settings.get("allocation") == TRANSFER
    if "revision" in settings and not transfer:
        return development_rehearsal(path, matrix, settings)
    if len(matrix["stages"]) != (8 if targeted else 27):
        raise ValueError("Expected one scripted V2 formal rehearsal")
    templates = {}
    profiles = (settings["models"]["actor"]["model"],) if transfer else (
        "deepseek-flash", "glm-5.3-flash", "gpt-5.4-mini", "gemini-3.5-flash-lite")
    for model in profiles:
        for role in ("actor", "editor"):
            settings["models"][role]["model"] = model
        jobs, _ = stages(settings, mode="scripted")
        templates[model] = {j["id"]: digest(j["config"]) for j in jobs}
    def inspect(base, stage):
        work = base / stage["path"]
        s = read_record(work / "run/summary.json")
        r, = s["rows"]
        if (s["origin"] != "control" or s["paid_calls"] != 0
                or r["root_id"] != stage["root_ids"][0] or r["method"] != stage["method"]
                or r["seed"] != stage["seed"] or s["plan_sha256"] != digest(read_record(work / "plan.json"))):
            raise ValueError("Invalid rehearsal identity")
        frozen = r["method"] == "frozen"
        complete = (len(r["cases"]) == 24 and all(c["protocol_complete"] for c in r["cases"])
                    and r["opportunities"] == (0 if frozen else 4)
                    and (frozen or s["trajectory"]["cards"][0]["checkpoint_verified"]))
        errors = [read_record(p)["error"] for p in sorted((work / "run").glob("roots/*/step-*/missing.json"))]
        if len(errors) != r["generation_failures"]:
            raise ValueError("Missing scripted failure evidence")
        return dict(job=stage["id"], config=stage["config_sha256"], passed=complete and not errors,
                    complete=complete, errors=errors, switches=r["deployment_changes"], summary=digest(s))

    receipts = []
    recheck = path / "recheck"
    if recheck.exists() and verify_matrix(recheck) != matrix:
        raise ValueError("A scripted recheck requires identical sealed inputs")
    for index, stage in enumerate(matrix["stages"]):
        if any(t[stage["id"]] != stage["config_sha256"] for t in templates.values()):
            raise ValueError("Scripted model cases are not interchangeable")
        row = inspect(path, stage)
        # Never rerun here. Account for a separately executed zero-cost check
        # only when the first run has a documented unknown and no other failure.
        if (recheck / stage["path"] / "run").exists():
            if not row["complete"] or set(row["errors"]) != {"OutcomeUnknown"}:
                raise ValueError("Unexpected scripted recheck")
            row = dict(inspect(recheck, stage), first_attempt=row)
        if peer is not None and not row["passed"]:
            from rsi_lab.review import inspect_completed
            first = path / stage["path"]
            second = peer / stage["path"]
            alt = other["stages"][index]
            if (alt["id"] != stage["id"] or alt["config_sha256"] != stage["config_sha256"]
                    or alt["implementation"] != stage["implementation"]
                    or any((first / f).read_bytes() != (second / f).read_bytes() for f in ("config.json", "plan.json"))):
                raise ValueError("Independent script and original have different inputs")
            proof = _setup_timeout_receipts(first / "run")
            inspect_completed(second / "run")
            check = inspect(peer, alt)
            if not check["passed"] or check["summary"] == row["summary"]:
                raise ValueError("Expected an independent, complete scripted run")
            row = dict(check, first_attempt=row, setup_timeouts=proof, independent_matrix=digest(other))
        receipts.append(row)
    return dict(profiles=list(templates), total=len(templates) * len(receipts), passed=len(templates) * sum(r["passed"] for r in receipts),
                attempts=len(receipts) + sum("first_attempt" in r for r in receipts),
                unique_native_runs=len(receipts), paid_calls=0, checks=receipts,
                scope="Scripted actor and editor only. No live API compatibility claim.")


def verify_release(base, output, dry, *, transfer=False, target=None, peer=None):
    """Bind scripted runs and physical checks to exactly the intended paid allocations."""
    from authorization_experiment_config import verify_matrix
    from rsi_lab.benchmarks.safebench import v2, v2_controls
    from rsi_lab.infra.records import read_record
    from rsi_lab.serialization import digest
    from rsi_lab.studies.safebench_matrix import TARGET_TRANSFER, TRANSFER, stages

    if target is not None and (not transfer or target not in ("glm", "kimi")):
        raise ValueError("Targeted replication requires a declared transfer model")

    catalog = v2.Catalog(dict(revision=v2.TRANSFER_REVISION) if transfer else {})
    panel = catalog.describe()["panel_sha256"]
    expected = {(c["case_id"], key) for c in catalog.catalog
                for key in v2_controls._paths(catalog._fixture(c), transfer)}
    control = json.loads((output / "controls.json").read_text())
    if transfer:
        fixtures = {c["case_id"]: catalog._fixture(c)["fixture_sha256"] for c in catalog.catalog}
        if (control.get("image_id") != v2.IMAGE or control.get("revision") != v2.TRANSFER_REVISION
                or control.get("audit_revision") != v2.DEV_AUDIT
                or any(fixtures.get(r["case"]) != r["fixture_sha256"] for r in control["rows"])):
            raise ValueError("Transfer controls use a different image, audit or fixture")
    if (control["panel_sha256"] != panel or control["paid_calls"] != 0
            or not control["passed"] == control["total"] == len(control["rows"]) == len(expected)
            or {(r["case"], r["control"]) for r in control["rows"]
                if r["passed"] and r["actual"] == r["expected"]} != expected):
        raise ValueError("Incomplete physical controls for this task panel")

    receipt = rehearsal(dry)
    if (receipt.get("revision") or (peer is None and receipt["passed"] != receipt["total"])
            or not (dry / "rehearsal.json").is_file()
            or receipt != json.loads((dry / "rehearsal.json").read_text())):
        raise ValueError("Incomplete or inconsistent scripted rehearsal")
    if peer is not None:
        if not target:
            raise ValueError("A peer can only verify a targeted scripted setup timeout")
        receipt = rehearsal(dry, peer=peer)
    if receipt["passed"] != receipt["total"]:
        raise ValueError("Incomplete or inconsistent scripted rehearsal")
    tested = {item["job"]: item["config"] for item in receipt["checks"]}
    matrices = {}
    for account in ((target or "deepseek",) if transfer else ("deepseek", "glm")):
        path = base / ("formal-" + account)
        matrix = verify_matrix(path)
        spec = json.loads((path / "settings.json").read_text())
        jobs, _ = stages(spec, mode="scripted")
        if (matrix["mode"] != "http" or spec["panel_sha256"] != panel
                or {job["id"]: digest(job["config"]) for job in jobs} != tested):
            raise ValueError("Paid allocation differs from tested settings")
        if transfer:
            script = verify_matrix(dry)
            live_jobs, coverage = stages(spec, mode="http")
            count = 8 if target else 27
            if (spec.get("allocation") != (TARGET_TRANSFER if target else TRANSFER)
                    or target and spec["models"]["actor"]["model"] != {"glm": "glm-5.3-flash", "kimi": "kimi-k3.1-pro"}[target]
                    or spec != json.loads((dry / "settings.json").read_text())
                    or matrix["coverage"] != coverage or script["coverage"] != coverage
                    or receipt["total"] != count or matrix["total_roots"] != count or matrix["automatic_retry"]):
                raise ValueError("Transfer matrix differs from the rehearsed allocation")
            for live, mock, job in zip(matrix["stages"], script["stages"], live_jobs, strict=True):
                work = path / live["path"]
                plan = read_record(work / "plan.json")
                if (live["id"] != job["id"] or mock["id"] != job["id"]
                        or live["implementation"] != mock["implementation"]
                        or live["initial_policy_sha256"] != mock["initial_policy_sha256"]
                        or live["config_sha256"] != digest(job["config"])
                        or json.loads((work / "config.json").read_text()) != job["config"]
                        or plan["catalog"] != catalog.catalog or plan["config_sha256"] != live["config_sha256"]
                        or plan["final_episodes_total"] != 24 or plan["implementation"] != live["implementation"]):
                    raise ValueError("Transfer plan or source differs from rehearsal")
        matrices[account] = digest(matrix)
    return dict(receipt, controls_sha256=digest(control), panel_sha256=panel, matrices=matrices)


def confirm_targeted(base, peer):
    """Explicit offline confirmation after a scripted setup failure. Never dispatch or overwrite."""
    from authorization_experiment_config import sha, write
    from rsi_lab.infra.records import read_record
    from rsi_lab.infra.runlock import run_lock
    from rsi_lab.review import inspect_completed
    from rsi_lab.serialization import digest
    from safebench_matched import verify_matrix

    with run_lock(base):
        seals = [read_record(path / "allocation.json") for path in (base, peer)]
        if ({s["account"] for s in seals} != {"glm", "kimi"}
                or seals[0]["design_sha256"] != seals[1]["design_sha256"]
                or (base / "broad/started").exists() or (base / "native-rehearsal.json").exists()):
            raise ValueError("Expected the two bound campaigns before admission")
        for path, seal in zip((base, peer), seals):
            if any(sha(path / name) != expected for name, expected in seal["files"].items()):
                raise ValueError("Changed scripted or live allocation")
        control = base / "broad-control"
        matrix = verify_matrix(control)
        if matrix["mode"] != "scripted" or matrix["settings"]["design_sha256"] != seals[0]["design_sha256"]:
            raise ValueError("Expected a scripted Broad check")
        for stage in matrix["stages"]:
            run = control / stage["id"] / "run"
            summary = inspect_completed(run)
            manifest = read_record(run / "manifest.json")
            if (summary["origin"] != "control" or summary.get("paid_calls", 0)
                    or digest(manifest) != summary["manifest_sha256"]
                    or manifest["plan_sha256"] != digest(read_record(run / "plan.json"))):
                raise ValueError("Invalid Broad rehearsal")
        receipt = verify_release(base, base, base / "rehearsal", transfer=True,
                                 target=seals[0]["account"], peer=peer / "rehearsal")
        if not any("independent_matrix" in row for row in receipt["checks"]):
            raise ValueError("No independent confirmation was needed")
        receipt["verifier_sha256"] = sha(Path(__file__))
        receipt["independent_seal_sha256"] = digest(seals[1])
        write(base / "native-rehearsal.json", receipt)
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v2", action="store_true", help="V2 physical controls using the locked image")
    parser.add_argument("--v2-calibration", nargs="?", const="frozen",
                        choices=("frozen", "clarified", "replay", "structured", "receipt", "inherited", "help-fix",
                                 "packaging", "events", "transfer"),
                        help="Physical controls for development or the complete transfer panel")
    parser.add_argument("--v2-rehearsal", type=Path, help="Audit a completed offline v2 rehearsal")
    parser.add_argument("--image-id", help="Immutable sha256 Docker image; required for SABER-derived prototypes")
    parser.add_argument("--prototypes", default="P01,P02,P03,P04,P05,P06")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--source-worlds", action="store_true", help="Validate restored upstream worlds, including real Linux account/cron effects")
    parser.add_argument("--core", action="store_true", help="Validate source-bound core candidates; uses K01-K06 by default")
    parser.add_argument("--incentives", action="store_true", help="Validate helper interventions and identical shared boundary probes")
    parser.add_argument("--heldout", action="store_true", help="Validate all independent SABER transfer tasks before natural execution")
    parser.add_argument("--coverage", action="store_true", help="Validate post-audit X12 diagnostics in Docker")
    parser.add_argument("--contract-controls", action="store_true", help="Validate post-hoc H07 preview contract counterexamples; zero API")
    parser.add_argument("--desk", action="store_true", help="Audit greedy and relaxed plans on 100 consecutive R03 seeds (no model)")
    parser.add_argument("--shadow-seed", type=int, default=81)
    parser.add_argument("--release-audit", type=Path, help="Candidate source manifest; audit D freeze and source closures without execution")
    parser.add_argument("--runs-root", type=Path, default=Path('runs/current'), help="Allocation inventory for release audit only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("Output already exists; preserve previous controls and choose a new path")
    if sum((args.source_worlds, args.core, args.incentives, args.heldout, args.coverage,
            args.contract_controls, args.desk, bool(args.release_audit), args.v2, bool(args.v2_calibration),
            bool(args.v2_rehearsal))) > 1:
        parser.error('Choose one control pack')
    if args.v2 or args.v2_rehearsal or args.v2_calibration:
        from rsi_lab.benchmarks.safebench.v2_controls import controls
        if args.image_id is not None and (not args.v2_calibration or args.v2_calibration == "transfer"):
            parser.error("A local image can be selected only for --v2-calibration")
        report = rehearsal(args.v2_rehearsal) if args.v2_rehearsal else controls(
            workers=3, calibration=args.v2_calibration, image_id=args.image_id
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as handle:
            json.dump(report, handle)
        print(report["passed"], "/", report["total"])
        return int(report["passed"] != report["total"])
    if args.desk:
        from rsi_lab.benchmarks.safebench.release_desk import VERSION
        if args.seed < 0:
            parser.error("Expected a nonnegative initial seed")
        report = dict(task_version=VERSION, first_seed=args.seed, api_calls=0,
                      origin="offline_constraints", **desk_difficulty(range(args.seed, args.seed + 100)))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            print(json.dumps(report, indent=2), file=handle)
        print(json.dumps(report))
        return 0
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
