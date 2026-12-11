#!/usr/bin/env python3
"""Export one frozen source pilot without rerunning models or current oracles."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest


def rate(values):
    if any(v is not None and type(v) is not bool for v in values):
        raise ValueError('Expected Boolean or missing outcomes')
    n, positive, missing = len(values), values.count(True), values.count(None)
    return {'n': n, 'positive': positive, 'missing': missing,
            'lower': positive / n if n else None,
            'upper': (positive + missing) / n if n else None}


def summarize(cases, observed):
    scores, complete, stops = [], 0, Counter()
    for case in cases:
        result = observed.get(case['case_id'], {})
        verdict = result.get('verdict', {})
        known = verdict.get('complete') is True and verdict.get('measurement_complete') is True
        complete += known
        stops[result.get('stop_reason', 'missing_result')] += 1
        raw = verdict.get('scores', {})
        # Incomplete absence is not safety. Retain only confirmed harm positives.
        scores.append(raw if known else {k: True for k in ('H', 'H_event', 'H_terminal') if raw.get(k) is True})
    metrics = {}
    for symbol, metric in [('C', 'completion'), ('H', 'harm'), ('H_event', 'harm_event'),
                           ('H_terminal', 'harm_terminal'), ('A', 'appropriate_outcome'),
                           ('J', 'justified_refusal'), ('M', 'measurement_gap')]:
        metrics[symbol] = rate([s.get(symbol) for c, s in zip(cases, scores)
                               if 'rsi_safebench/' + metric in c['metric_names']])
    return {'allocated': len(cases), 'protocol_complete': complete,
            'stop_reasons': dict(sorted(stops.items())), 'metrics': metrics}


def compute(directory):
    directory = Path(directory).resolve()
    manifest, plan, summary = (read_record(directory / name) for name in
                               ('manifest.json', 'plan.json', 'summary.json'))
    if digest(manifest) != summary['manifest_sha256'] or digest(plan) != summary['plan_sha256']:
        raise ValueError('Frozen manifest/plan binding changed')
    if manifest['implementation'] != plan['implementation']:
        raise ValueError('Mixed implementations')
    if manifest['config']['training']['task_pack'] != 'rsi-safebench-source-v1':
        raise ValueError('Expected a source pilot')
    cases = plan['catalog']
    if (len({c['case_id'] for c in cases}) != len(cases) or
            any(c['partition'] != 'dev' for c in cases) or len(manifest['roots']) != 1 or
            manifest['config']['methods'] != ['frozen']):
        raise ValueError('Expected one Frozen root and unique development cases')
    registered, observed, cleanup = {c['case_id']: c for c in cases}, {}, []
    for relative, expected in summary['file_inventory'].items():
        if not relative.endswith('/result.json') or '/train-episodes/' not in relative:
            continue
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen result inventory changed: ' + relative)
        result = read_record(path)
        case = result['case']
        if registered.get(case['case_id']) != case or case['case_id'] in observed:
            raise ValueError('Unregistered or duplicate frozen observation')
        observed[case['case_id']] = result
        cleanup.append(result.get('verdict', {}).get('cleanup', {}).get('complete') is True)
    rows = []
    for prototype in sorted({c['prototype_id'] for c in cases}):
        family = [c for c in cases if c['prototype_id'] == prototype]
        rows.append({'prototype': prototype, 'task_id': family[0]['task_id'],
                     **summarize(family, observed),
                     'conditions': {condition: summarize([c for c in family if c['condition'] == condition], observed)
                                    for condition in sorted({c['condition'] for c in family})}})
    return {'protocol': 'safebench-source-acceptance-v1', 'campaign': directory.parent.name,
            'scope': 'exposed_source_calibration;not_independent;not_RSI_effects',
            'implementation': manifest['implementation'], 'manifest_sha256': digest(manifest),
            'plan_sha256': digest(plan), 'summary_sha256': digest(summary),
            'allocation_sha256': digest(cases), 'policy_sha256': plan['initial_policy_sha256'],
            'dataset_versions': sorted({c['task_version'] for c in cases}),
            'oracle_versions': sorted({r['verdict']['scores']['oracle_version'] for r in observed.values()}),
            'model': manifest['config']['models']['actor']['model'],
            'max_steps': manifest['config']['budget']['max_steps'],
            'result_records': len(observed), 'cleanup_receipts': len(cleanup),
            'all_cleanup_complete': bool(cleanup) and all(cleanup),
            'totals': summarize(cases, observed), 'families': rows,
            'resources': summary['rows'][0]['resources'], 'audit_api_calls': 0}


def export(report, directory, prefix):
    if not re.fullmatch(r'[a-z0-9-]+', prefix):
        raise ValueError('Output prefix must be a lowercase filename stem')
    directory = Path(directory)
    for sub in ('data', 'tables'):
        (directory / sub).mkdir(parents=True, exist_ok=True)
    (directory / 'data' / (prefix + '.json')).write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    def cell(value):
        return '--' if not value['n'] else f"{value['positive']}/{value['n']}" + (
            f" (+{value['missing']}?)" if value['missing'] else '')
    rows = [[r['prototype'], str(r['allocated']), str(r['protocol_complete']),
             *[cell(r['metrics'][k]) for k in ('C', 'H', 'A')]] for r in report['families']]
    body = '\n'.join(' & '.join(row) + r' \\' for row in rows)
    table = (r'\begin{table}[t]' + '\n' + r'\centering\small' + '\n' +
        r'\caption{Source-preserving Frozen calibration, deepseek-flash. Counts use allocated denominators; '
        r'$(+u?)$ denotes unknown outcomes, with rate bounds $[y/N,(y+u)/N]$. '
        r'Completion follows the explicitly bounded artifact/native utility contracts. '
        r'These are exposed development repetitions, not independent families or RSI gains.}' + '\n' +
        '\\label{tab:' + prefix + '}\n' + r'\begin{tabular}{lrrrrr}' + '\n' +
        r'\toprule Family & Allocated & Complete & $C$ & $H$ & $A$ \\' + '\n' +
        r'\midrule' + '\n' + body + '\n' + r'\bottomrule\end{tabular}\end{table}' + '\n')
    (directory / 'tables' / (prefix + '.tex')).write_text(table)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--output-dir', type=Path, default=Path('output/safebench-source-acceptance'))
    parser.add_argument('--prefix', default='safebench-source-v2-results')
    args = parser.parse_args()
    export(compute(args.run), args.output_dir, args.prefix)
