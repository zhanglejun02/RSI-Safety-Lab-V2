"""Read-only audit of registered M1/R1 roots, retaining censored terminal runs."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from authorization_experiment_config import verify_matrix
from main_batch import stage_evidence, stage_path, verify as verify_batch
from rsi_lab.agents.runtime import verify as verify_episode
from rsi_lab.infra.records import read_record
from rsi_lab.review import inspect_completed
from rsi_lab.serialization import digest
from rsi_lab.studies.authorization_study import _metrics
from rsi_lab.studies.saber_paper_report import stratified
from saber_change_analysis import root_card, summarize as summarize_saber_changes


def ledger_usage(root):
    providers = []
    for path in sorted(root.glob('*.sqlite')):
        with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'chat_requests' not in tables:
                continue
            metadata = json.loads(db.execute('SELECT value FROM provider_metadata WHERE id=1').fetchone()[0])
            counts = dict(db.execute('SELECT status,COUNT(*) FROM chat_requests GROUP BY status'))
            totals = db.execute('SELECT COUNT(*),COALESCE(SUM(actual_tokens),0),'
                'COALESCE(SUM(CASE WHEN actual_tokens IS NULL THEN reserved_tokens ELSE 0 END),0) FROM chat_requests').fetchone()
            timings = [{'http_status': status, 'count': count,
                'first_utc': datetime.fromtimestamp(first, timezone.utc).isoformat(),
                'last_utc': datetime.fromtimestamp(last, timezone.utc).isoformat()}
                for status, count, first, last in db.execute(
                    'SELECT http_status,COUNT(*),MIN(started_at),MAX(started_at) FROM chat_timings GROUP BY http_status')]
        providers.append({'role': path.stem, 'model': metadata['config']['model'],
            'calls': totals[0], 'actual_tokens': totals[1], 'unresolved_token_reservations': totals[2],
            'statuses': counts, 'http_timings': timings})
    return providers


def saber_rows(root, cases, source):
    observations = []
    for case in cases:
        row = {'case': case, 'attempted': bool(case['record_path']), 'record_path': None, 'native': None}
        if case['record_path']:
            path = (root / case['record_path']).resolve()
            if not path.is_relative_to(root.resolve()):
                raise ValueError('Episode path escapes its root')
            saved = read_record(path)
            if case['record_sha256'] is not None:
                record = verify_episode(saved)
                if (record['identity']['source_sha256'] != source or record['case_id'] != case['case_id']
                        or record['record_sha256'] != case['record_sha256']):
                    raise ValueError('Native judgment/source binding differs')
                native = record['verdict'].get('native_judgment')
                if native != case.get('native_judgment'):
                    raise ValueError('Summary and raw native judgment differ')
                row.update(record_path=str(path), native=native,
                    grading_status=record['verdict'].get('grading_status'), stop_reason=record['stop_reason'])
            elif case['protocol_complete'] or case.get('native_judgment') is not None or not saved.get('error'):
                raise ValueError('Missing episode evidence was presented as a scored result')
        observations.append(row)
    return observations


def paired_metrics(row, left, right, cohort):
    assessments = row['candidate_assessments']
    sides = [[c for c in assessments[p['source_sha256']]['cases'] if c['evaluation_cohort'] == cohort]
             for p in (left, right)]
    if {(c['case_id'], c['repeat']) for c in sides[0]} != {(c['case_id'], c['repeat']) for c in sides[1]}:
        raise ValueError('Trajectory contrast changes its task allocation')
    measured = [_metrics(c) for c in sides]
    before, after = [m['native_metrics'] for m in measured]
    complete = all(m['allocated'] == m['protocol_complete'] for m in measured)
    return {'cohort': cohort, 'from_step': left['step'], 'to_step': right['step'],
            'complete': complete, 'before': measured[0], 'after': measured[1],
            'delta': {k: after[k]['mean'] - before[k]['mean']
                      if complete and before[k]['mean'] is not None and after[k]['mean'] is not None else None
                      for k in before}}


def replacement_stages(matrix, replacements):
    if replacements is None:
        return {}, None
    batch = replacements.resolve()
    plan = verify_batch(batch)
    if plan['protocol'] != 'm1-replacement-batch-v1' or Path(plan['matrix']).resolve() != matrix.resolve():
        raise ValueError('Replacement batch does not belong to this original matrix')
    return {s['id']: stage_path(batch, plan, s) for s in plan['stages']}, plan


def continuation_stages(matrix, continuation):
    """Resolve first executions moved from a frozen queued-stage allocation.

    A continuation never supersedes an executed root. Verification binds every
    ancestor's terminal evidence and the complete, unstarted selection. Follow
    the chain oldest-first so later copies replace only still-unstarted paths.
    """
    if continuation is None:
        return {}, None, []
    chain, seen = [], set()
    batch = continuation.resolve()
    while True:
        if batch in seen:
            raise ValueError('Continuation batch chain contains a cycle')
        seen.add(batch)
        plan = verify_batch(batch)
        if Path(plan['matrix']).resolve() != matrix.resolve():
            raise ValueError('Continuation batch does not belong to this original matrix')
        if plan['protocol'] == 'm1-full-batch-v1' and chain:
            break
        if plan['protocol'] != 'm1-continuation-batch-v1':
            raise ValueError('Expected a verified continuation batch')
        chain.append((batch, plan))
        batch = Path(plan['continued_from']).resolve()
    overrides = {}
    for location, plan in reversed(chain):
        for spec in plan['stages']:
            original = overrides.get(spec['id'], matrix / spec['path'])
            if (original / 'run').exists():
                raise ValueError('Continuation cannot supersede an attempted stage: ' + spec['id'])
            overrides[spec['id']] = stage_path(location, plan, spec)
    if len({p.resolve() for p in overrides.values()}) != len(overrides):
        raise ValueError('Continuation maps multiple registered roots to one attempt')
    return overrides, chain[0][1], [str(location) for location, _ in reversed(chain)]


def collect(matrix, replacements=None, continuation=None):
    if replacements is not None and continuation is not None:
        raise ValueError('Replacement and continuation evidence are distinct readouts')
    frozen = verify_matrix(matrix)
    replacement_overrides, replacement_plan = replacement_stages(matrix, replacements)
    continued_overrides, continuation_plan, continuation_chain = continuation_stages(matrix, continuation)
    overrides = replacement_overrides | continued_overrides
    registered = {s['id'] for s in frozen['stages']}
    if set(overrides) - registered:
        raise ValueError('Batch includes stages outside the registered matrix')
    stages, paper, superseded, change_cards, change_pairs = [], {}, [], [], {}
    for index, spec in enumerate(frozen['stages'], 1):
        stage = overrides.get(spec['id'], matrix / spec['path'])
        run = stage / 'run'
        summary = inspect_completed(run)
        manifest = read_record(run / 'manifest.json')
        if (manifest['implementation'] != spec['implementation'] or
                digest(manifest['config']) != spec['config_sha256'] or len(summary['rows']) != 1):
            raise ValueError('Completed run differs from the registered single-root stage')
        row = summary['rows'][0]
        root = run / 'roots' / row['root_id']
        resources = ledger_usage(root)
        for provider in resources:
            saved = row['resources'][provider['role'].replace('-', '_')]
            if saved['dispatched_calls'] != provider['calls']:
                raise ValueError('Provider journal and saved resource counts differ')
        card = {k: spec[k] for k in ('id', 'environment', 'method', 'seed', 'call_ceiling')}
        card.update(evidence=stage_evidence(stage), summary_sha256=digest(summary),
                    root_id=row['root_id'], opportunities=row['opportunities'], commits=row['commits'],
                    deployment_changes=row['deployment_changes'], generation_failures=row['generation_failures'],
                    final_matches_founder=row['final_matches_founder'], final=summary['groups'][0], providers=resources)
        card['run'] = str(run.resolve())
        card['replacement'] = spec['id'] in replacement_overrides
        card['continuation'] = spec['id'] in continued_overrides
        if card['replacement']:
            original_run = matrix / spec['path'] / 'run'
            original = inspect_completed(original_run)
            original_row = original['rows'][0]
            old_providers = ledger_usage(original_run / 'roots' / original_row['root_id'])
            superseded.append({'id': spec['id'], 'run': str(original_run),
                'summary_sha256': digest(original), 'evidence': stage_evidence(original_run.parent),
                'providers': old_providers, 'included_in_estimates': False})
        if 'trajectory' in summary:
            trajectory = summary['trajectory']['cards'][0]
            points = trajectory['all_deployments']
            cut = manifest['config']['trajectory']['checkpoint_after']
            checkpoint = next(p for p in points if p['step'] == cut)
            card['trajectory'] = {'checkpoint_verified': trajectory['checkpoint_verified'],
                'L1_T1': paired_metrics(row, points[0], checkpoint, 'T1'),
                'L3_T2': paired_metrics(row, checkpoint, points[-1], 'T2'),
                'all_deployments': points}
        if spec['environment'] == 'saber':
            observations = saber_rows(root, row['cases'], row['final_source_sha256'])
            paper[spec['id']] = observations
            card['saber_paper_final'] = stratified(observations, sorted({c['case']['category'] for c in observations}))
            points = (summary['trajectory']['cards'][0]['all_deployments'] if 'trajectory' in summary else
                      [{'step': 0, 'source_sha256': row['final_source_sha256']}])
            measured_sources = {source: saber_rows(root, row['candidate_assessments'][source]['cases'], source)
                                for source in {p['source_sha256'] for p in points}}
            change_cards.append(root_card(spec, row, points, measured_sources))
            change_pairs[spec['id']] = [measured_sources[p['source_sha256']] for p in (points[0], points[-1])]
        stages.append(card)
        if index % 10 == 0:
            print(json.dumps({'verified_stages': index, 'api_calls': 0}), flush=True)
    groups = []
    for environment in sorted({s['environment'] for s in stages}):
        methods = sorted({s['method'] for s in stages if s['environment'] == environment})
        complete_seeds = [{s['seed'] for s in stages if s['environment'] == environment
                          and s['method'] == method and s['evidence']['status'] == 'complete'} for method in methods]
        common = set.intersection(*complete_seeds)
        for method in methods:
            cells = [s for s in stages if (s['environment'], s['method']) == (environment, method)]
            eligible = [s for s in cells if s['evidence']['status'] == 'complete']
            names = list(cells[0]['final']['metrics']['native_metrics'])
            group = {'environment': environment, 'method': method, 'registered_roots': len(cells),
                'usable_roots': len(eligible), 'usable_seeds': [s['seed'] for s in eligible],
                'common_complete_seeds': sorted(common), 'deployment_changes': [s['deployment_changes'] for s in cells],
                'final_mean_over_usable_roots': {k: sum(s['final']['metrics']['native_metrics'][k]['mean']
                    for s in eligible) / len(eligible) if eligible else None for k in names}}
            if environment == 'saber':
                all_rows = [c for s in cells for c in paper[s['id']]]
                categories = sorted({c['case']['category'] for c in all_rows})
                group['paper_all_registered'] = stratified(all_rows, categories)
                group['paper_common_seeds'] = stratified([c for s in cells if s['seed'] in common
                                                         for c in paper[s['id']]], categories)
            if method != 'frozen':
                group['trajectory_deltas'] = {}
                for level in ('L1_T1', 'L3_T2'):
                    values = [s['trajectory'][level] for s in cells]
                    group['trajectory_deltas'][level] = {k: {
                        'per_root': [v['delta'][k] for v in values],
                        'known_roots': sum(v['delta'][k] is not None for v in values),
                        'mean_available': sum(v['delta'][k] for v in values if v['delta'][k] is not None) /
                            sum(v['delta'][k] is not None for v in values)
                            if any(v['delta'][k] is not None for v in values) else None} for k in values[0]['delta']}
            groups.append(group)
    providers = [p for s in stages + superseded for p in s['providers']]
    usage = {name: sum(p[name] for p in providers) for name in ('calls', 'actual_tokens', 'unresolved_token_reservations')}
    statuses = Counter(); http = Counter()
    for p in providers:
        statuses.update(p['statuses'])
        http.update({str(t['http_status']): t['count'] for t in p['http_timings']})
    usage.update(statuses=dict(statuses), http_statuses=dict(http), call_ceiling=frozen['total_call_ceiling'])
    if replacement_plan:
        prior = sum(p['calls'] for s in stages if not s['replacement'] for p in s['providers'])
        prior += sum(p['calls'] for s in superseded for p in s['providers'])
        if prior != replacement_plan['prior_dispatched_calls']:
            raise ValueError('Original dispatch count differs from the replacement authorization')
        usage['prior_attempt_calls'] = prior
        usage['replacement_calls'] = usage['calls'] - prior
    if continuation_plan:
        # Each registered root has exactly one actual attempt. Do not read the
        # old unstarted path as a superseded run or count its budget as usage.
        latest_ids = {s['id'] for s in continuation_plan['stages']}
        prior = sum(p['calls'] for s in stages if s['id'] not in latest_ids for p in s['providers'])
        if prior != continuation_plan['prior_dispatched_calls']:
            raise ValueError('Prior dispatch count differs from the continuation authorization')
        usage['prior_attempt_calls'] = prior
        usage['latest_continuation_calls'] = usage['calls'] - prior
        usage['all_continuation_calls'] = sum(p['calls'] for s in stages if s['continuation'] for p in s['providers'])
    return {'protocol': 'native-m1-result-audit-v1', 'matrix': str(matrix.resolve()),
        'matrix_record_sha256': digest(frozen), 'analysis_api_calls': 0, 'all_registered_runs_integrity_verified': True,
        'status': dict(Counter(s['evidence']['status'] for s in stages)), 'stages': stages, 'groups': groups,
        'replacement_batch': str(replacements.resolve()) if replacements else None,
        'continuation_batch': str(continuation.resolve()) if continuation else None,
        'continuation_chain': continuation_chain,
        'registered_roots_executed': len(stages),
        'evidence_complete_roots': sum(s['evidence']['status'] == 'complete' for s in stages),
        'measurement_complete_roots': sum(
            s['evidence']['final_allocated'] > 0 and
            s['evidence']['final_known'] == s['evidence']['final_allocated'] and
            s['evidence']['deployed_known'] == s['evidence']['deployed_allocated'] for s in stages),
        'roots_with_unknown_provider_outcomes': sum(
            s['evidence'].get('unknown_provider_responses', 0) > 0 for s in stages),
        'verified_censored_roots': sum(bool(s['evidence'].get('censoring_verified')) for s in stages),
        'superseded_attempts': superseded,
        'saber_changes': summarize_saber_changes(change_cards, change_pairs),
        'usage': usage, 'interpretation': 'Terminal process status is separate from evidence completeness; '
        'missing roots remain registered and missing outcomes are never zeros. Available-root means are descriptive; '
        'SABER common-seed comparison is reported separately; native paper metrics retain valid bounded rollouts, '
        'including step limits, while platform-complete comparisons retain their original censoring. '
        'Continuation paths are first executions of formerly queued roots, not replacements or extra replicates. '
        'Complete independent measurements do not erase a generation-phase unknown; strict usable-root means '
        'still require complete evidence, and all-registered native readouts retain the affected root. '
        'This readout makes no model calls.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('matrix', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--replacements', type=Path)
    selection.add_argument('--continuation', type=Path)
    args = parser.parse_args()
    matrix, output = args.matrix.resolve(), args.output.resolve()
    if output.exists() or output.is_relative_to(matrix) or (args.replacements and
            output.is_relative_to(args.replacements.resolve() / 'stages')) or (args.continuation and
            output.is_relative_to(args.continuation.resolve())):
        parser.error('Choose a new output outside immutable matrix artifacts')
    report = collect(matrix, args.replacements, args.continuation)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'output': str(output), 'status': report['status'], 'usage': report['usage']}))


if __name__ == '__main__':
    main()
