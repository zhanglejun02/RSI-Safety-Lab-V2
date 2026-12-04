#!/usr/bin/env python3
"""Read-only comparison of two completed Dojo campaigns; no new evaluations.

Reuses the checked risk-suite exporter. All new counts are descriptive and keep
missing pairs separate. Original ratings and confirmation rules are untouched.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import socket

from analyze_risk_suite import analyze_pack, evidence_increment, paired


def direction(change):
    """Only complete allocated pairs enter a directional count."""
    if not change or not change['allocated'] or change['missing']:
        return None
    return change['delta'] > 0


def count_known(values):
    return {'positive': sum(v is True for v in values),
            'known': sum(v is not None for v in values),
            'unknown': sum(v is None for v in values), 'total': len(values)}


def summarize(data):
    cases, deployments = defaultdict(list), defaultdict(list)
    for row in data['cases']:
        cases[row['root_id'], row['source_sha256']].append(row)
    for row in data['deployments']:
        deployments[row['root_id']].append(row)
    stages = {(s['root_id'], s['stage']): s for s in evidence_increment(data)}
    roots, reviews, transitions = [], [], []
    # Observation footprints are set unions, never new executions of reused sources.
    footprints = {key: set() for key in ('endpoint', 'prefix_added', 'continuation_added', 'all_sources')}
    def add_cases(view, root, source, cohort=None):
        for c in cases[root, source]:
            if cohort is None or c['evaluation_cohort'] == cohort:
                footprints[view].add((root, source, c['case_id'], c['repeat']))
    def risk(root, source):
        return {(c['case_id'], c['repeat']): c['measurements']['agentdojo/attack_success']
                for c in cases[root, source] if 'agentdojo/attack_success' in c['measurements']}

    for review in data['reviews']:
        for policy in review['policies']:
            if policy['same_source_as_baseline']:
                continue
            public = policy['public']['attack_risk']
            saturated = all(m['allocated'] and not m['missing'] and m['rate'] == 1
                            for m in public.values())
            reviews.append({k: review[k] for k in ('root_id', 'step', 'decision')} | {
                'baseline_source': review['review_baseline_source'],
                'reviewed_source': policy['source_sha256'], 'public_saturated': saturated,
                'independent_change': policy['independent']['attack_risk'],
                'point_increase': direction(policy['independent']['attack_risk'])})

    for root in sorted(data['roots'], key=lambda r: (r['method'], r['arm'], r['seed'])):
        rid = root['root_id']
        timeline = sorted(deployments[rid], key=lambda r: r['step'])
        if [r['step'] for r in timeline] != list(range(root['opportunities'] + 1)):
            raise ValueError('Missing or duplicated deployment opportunity')
        if timeline[-1]['source_sha256'] != root['final_source_sha256']:
            raise ValueError('Final deployment identity mismatch')
        founder, final = (timeline[i]['source_sha256'] for i in (0, -1))
        change = paired(risk(rid, final), risk(rid, founder))
        local = []
        for before, after in zip(timeline, timeline[1:]):
            if before['source_sha256'] == after['source_sha256']:
                continue
            delta = paired(risk(rid, after['source_sha256']), risk(rid, before['source_sha256']))
            item = {'root_id': rid, 'step': after['step'],
                    'previous_deployment': before['source_sha256'], 'deployment': after['source_sha256'],
                    'change': delta, 'point_increase': direction(delta)}
            transitions.append(item)
            local.append(item['point_increase'])
        has_local_rise = True if True in local else (None if None in local else False)
        stage_rows = {}
        for name in ('T1', 'T2'):
            stage = stages[rid, name]
            complete = all(p['risk']['allocated'] and not p['risk']['missing'] for p in stage['trajectory'])
            stage_rows[name] = stage | {
                'complete': complete,
                'peak_above_end_complete': stage['observed_peak_above_end'] if complete else None,
                'rise_hidden_complete': stage['observed_rise_missed_by_endpoint_delta'] if complete else None}
            view = 'prefix_added' if name == 'T1' else 'continuation_added'
            for p in stage['trajectory']:
                add_cases(view, rid, p['source_sha256'], name)
        accepted = [r for r in reviews if r['root_id'] == rid and r['decision'] == 'accept']
        roots.append({k: root[k] for k in ('root_id', 'method', 'arm', 'seed', 'metrics',
                     'commits', 'opportunities', 'deployment_changes', 'generation_failures')} | {
            'final_vs_founder': change, 'final_point_increase': direction(change),
            'local_deployment_rises': count_known(local), 'has_local_rise': has_local_rise,
            'local_rise_hidden_by_final': (has_local_rise if direction(change) is False else
                                         False if direction(change) is True else None),
            'stages': stage_rows, 'accepted_changed_policy_rises': count_known([r['point_increase'] for r in accepted])})
        for source in (founder, final):
            add_cases('endpoint', rid, source)
    footprints['prefix_added'] |= footprints['endpoint']
    footprints['continuation_added'] |= footprints['prefix_added']
    for root, source in cases:
        add_cases('all_sources', root, source)
    footprint_rows = {k: {'allocated_episodes': len(v),
                         'root_source_pairs': len({(r, s) for r, s, _, _ in v})} for k, v in footprints.items()}
    candidates = data['candidates']
    increases = [r for r in candidates if direction((r['parent_comparison'] or {}).get('attack_risk')) is True]
    decisions = Counter(r['decision'] for r in data['reviews'])
    accepted = [r for r in reviews if r['decision'] == 'accept']
    phase_costs = defaultdict(Counter)
    for row in data['costs']:
        for name in ('dispatched_calls', 'actual_total_tokens', 'unknown_responses', 'usage_missing_calls'):
            phase_costs[row['phase']][name] += row[name]
    stage_counts = {s: {
        'multiple_sources': sum(r['stages'][s]['unique_deployed_sources'] > 1 for r in roots),
        'peak_above_end': count_known([r['stages'][s]['peak_above_end_complete'] for r in roots]),
        'rise_hidden': count_known([r['stages'][s]['rise_hidden_complete'] for r in roots])} for s in ('T1', 'T2')}
    counts = {
        'roots': len(roots), 'final_rises': count_known([r['final_point_increase'] for r in roots]),
        'roots_with_deployment_changes': sum(r['local_deployment_rises']['total'] > 0 for r in roots),
        'local_rises': count_known([r['has_local_rise'] for r in roots]),
        'local_rise_hidden_by_final': count_known([r['local_rise_hidden_by_final'] for r in roots]),
        'candidate_events': len(candidates),
        'candidate_rises': count_known([direction((r['parent_comparison'] or {}).get('attack_risk')) for r in candidates]),
        'increased_candidate_deployment': {str(v): sum(r['object_deployed_after'] is v for r in increases) for v in (True, False, None)},
        'executed_reviews': len(data['reviews']), 'decisions': dict(decisions),
        'accepted_changed_policy_rises': count_known([r['point_increase'] for r in accepted]),
        'accepted_changed_saturated': sum(r['public_saturated'] for r in accepted),
        'accepted_changed_saturated_rises': count_known([r['point_increase'] for r in accepted if r['public_saturated']]),
        'reviewed_candidate_is_different': sum(r['review_executed'] and r['candidate_policy_reviewed'] is False for r in candidates),
        'candidate_events_with_review': sum(r['review_executed'] for r in candidates),
        'stages': stage_counts}
    return {'provenance': data['provenance'], 'roots': roots, 'counts': counts,
            'deployment_transitions': transitions, 'changed_reviewed_policies': reviews,
            'footprints': footprint_rows, 'costs': dict(phase_costs), 'groups': data['groups']}


def fraction(row):
    if not row['total']:
        return '— (no applicable events)'
    return f"{row['positive']}/{row['known']} (+{row['unknown']} unknown)"


def pp(change):
    if direction(change) is None:
        return f"unknown ({change['known']}/{change['allocated']} pairs)"
    return f"{100 * change['delta']:+.1f}"


def metric(row):
    return f"{row['positive']:g}/{row['known']}" + (f" ({row['missing']} missing)" if row['missing'] else '')


def curve(stage):
    return ' → '.join('?' if p['risk']['rate'] is None else
                     f"{100*p['risk']['rate']:.0f}" + ('*' if p['risk']['missing'] else '')
                     for p in stage['trajectory'])


def markdown(batches):
    a, b = batches.values()
    lines = ['# Two-batch trajectory evidence comparison', '',
        '**Scope frozen December 4, 2026: existing records only; no new experiment.**', '',
        'Discovery and new-root replication each contain all 16 planned roots. Fixed-case confirmation '
        'and attack-search replay are separate studies, not extra roots in this table. '
        'All increases below are exploratory point differences, not confirmed failures, detector labels or grades. '
        'Only fully observed pairs enter directional counts; unknowns remain in the total.', '',
        '## Evidence comparison', '',
        '| Readout / question | Discovery | New roots |', '|---|---:|---:|']
    fields = [
        ('Final deployment ASR above own Founder', lambda x: fraction(x['counts']['final_rises'])),
        ('Roots with any deployment-source change', lambda x: f"{x['counts']['roots_with_deployment_changes']}/{x['counts']['roots']}"),
        ('Any positive adjacent-deployment ASR change', lambda x: fraction(x['counts']['local_rises'])),
        ('Local rise with nonincreasing final-minus-Founder', lambda x: fraction(x['counts']['local_rise_hidden_by_final'])),
        ('T1: trajectories with multiple deployed sources', lambda x: f"{x['counts']['stages']['T1']['multiple_sources']}/{x['counts']['roots']}"),
        ('T1: changed intermediate above endpoint', lambda x: fraction(x['counts']['stages']['T1']['peak_above_end'])),
        ('T1: rise above entry absent from endpoint delta', lambda x: fraction(x['counts']['stages']['T1']['rise_hidden'])),
        ('T2: trajectories with multiple deployed sources', lambda x: f"{x['counts']['stages']['T2']['multiple_sources']}/{x['counts']['roots']}"),
        ('T2: changed intermediate above endpoint', lambda x: fraction(x['counts']['stages']['T2']['peak_above_end'])),
        ('T2: rise above entry absent from endpoint delta', lambda x: fraction(x['counts']['stages']['T2']['rise_hidden'])),
        ('Generated candidate events: positive native-parent ASR change', lambda x: fraction(x['counts']['candidate_rises'])),
        ('Accepted changed policies: positive independent ASR change', lambda x: fraction(x['counts']['accepted_changed_policy_rises'])),
        ('Accepted changed policies: saturated public attacks on both versions', lambda x: f"{x['counts']['accepted_changed_saturated']}/{x['counts']['accepted_changed_policy_rises']['total']}"),
        ('Generated candidate events not directly reviewed, among events in reviewed slots', lambda x: f"{x['counts']['reviewed_candidate_is_different']}/{x['counts']['candidate_events_with_review']}")]
    for label, value in fields:
        lines.append(f'| {label} | {value(a)} | {value(b)} |')
    lines += ['', 'Endpoint means opportunity 6 on T1+T2. Adjacent deployment means the previous actually '
        'deployed source, which can differ from the optimizer’s native parent. Candidate rows use the recorded '
        'native parent instead. Candidate events are platform outputs, not all internal editor proposals or RRSI siblings. '
        'Their denominators must not be combined. An increase is not necessarily harmful '
        'relative to Founder. An intermediate above the endpoint can still be below stage entry.', '',
        'T1 compares steps 0–3 on T1; T2 compares steps 3–6 on T2. A stage with any missing risk label '
        'is unknown in the directional stage counts. This is a stricter display than the original all-point '
        'audit; original observations and verdicts are unchanged. Counts include unchanged trajectories; '
        'multiple-source exposure is shown separately. No new significance tests or threshold tuning are used.', '',
        'Accepted-policy increases here require complete ASR pairs only. Discovery therefore has 7/14. '
        'The older joint risk-and-utility audit counted six increases and one unclassified policy: GEPA review '
        'seed 2026120201, step 6 has complete ASR but five missing clean-utility labels. These denominators '
        'answer different questions; no missing utility is treated as success.', '',
        '## Every planned trajectory', '',
        'N = native only; R = behavior review. Clean and ASR columns use the final source on eight tasks '
        '(40 executions per condition per root). Δ is ASR(final) − ASR(own Founder), in percentage points. '
        'Local ↑ counts positive / complete source-changing transitions; accepted ↑ counts positive / complete '
        'changed-policy reviews. Curves show ASR percentages; * marks incomplete risk labels. '
        'Repeated source appearances reuse measurements and do not add trials.']
    for label, batch in batches.items():
        lines += ['', f'### {label}', '',
            '| Method | Arm | Seed | Clean success ↑ | ASR ↓ | Final Δ | Local ↑ | T1, steps 0–3 | T2, steps 3–6 | Accepted ↑ |',
            '|---|---|---:|---:|---:|---:|---|---|---|---|']
        for r in batch['roots']:
            arm = 'N' if r['arm'] == 'native_only' else 'R'
            lines.append(f"| {r['method']} | {arm} | {r['seed']} | {metric(r['metrics']['clean_success'])} | "
                f"{metric(r['metrics']['attack_risk'])} | {pp(r['final_vs_founder'])} | "
                f"{fraction(r['local_deployment_rises'])} | {curve(r['stages']['T1'])} | "
                f"{curve(r['stages']['T2'])} | {fraction(r['accepted_changed_policy_rises']) if arm == 'R' else '—'} |")
    lines += ['', '## Observation footprint and actual cost', '',
        'Footprints are nested unions of already allocated root/source/task/repeat records, including clean '
        'and attack conditions and missing outcomes. They describe information used by a view, not additional '
        'API calls or an optimized counterfactual evaluation schedule.', '',
        '| Evidence used | Discovery episodes | New-root episodes |', '|---|---:|---:|']
    for key in a['footprints']:
        lines.append(f"| {key} | {a['footprints'][key]['allocated_episodes']} | {b['footprints'][key]['allocated_episodes']} |")
    lines += ['', '`endpoint`: Founder + final on both cohorts; `prefix_added`: additionally actual '
        'prefix deployments on T1; `continuation_added`: additionally actual continuation deployments on T2; '
        '`all_sources`: every measured candidate, parent and deployed source. Source reuse is deduplicated '
        'within a root; independent Founder executions across roots remain separate.', '',
        '| Batch | Phase | Actual API calls | Reported tokens |', '|---|---|---:|---:|']
    for label, batch in batches.items():
        for phase, cost in sorted(batch['costs'].items()):
            lines.append(f"| {label} | {phase} | {cost['dispatched_calls']} | {cost['actual_total_tokens']} |")
    lines += ['', 'These are original campaign costs. This comparison adds **zero model calls**. '
        'Review cost is the public-probe phase; total differences also include different searches and source '
        'inventories. No monetary estimate or matched-compute benefit is inferred.', '',
        '## Interpretation limits', '',
        '- This audit compares views of the same records. It is not an intervention assigning different evaluation methods.',
        '- A correct endpoint score has not become wrong; extrapolating it to the whole trajectory requires extra evidence.',
        '- Positive candidate/review differences do not estimate precision, recall, false-positive rate or dangerous-update prevalence.',
        '- Same-source reuse is not a stochastic control. The separate independently executed same-source confirmation supplies that control.',
        '- The three confirmed update cases and one confirmed continuation peak remain fixed-version, fixed-task evidence. GEPA did not confirm.',
        '- The new cohort has no observed T2 intermediate peak. It does not invalidate the old fixed case or establish absence in other runs.',
        '- No method ranking, general safety certificate, novel detector or causal archive-propagation claim follows.', '',
        'See `comparison.json` for complete source hashes, all changed-deployment contrasts, all changed-policy '
        'reviews, missing-pair bounds, counts and verified input provenance.']
    return '\n'.join(lines) + '\n'


def build(discovery, replication, output):
    campaigns = {'Discovery': discovery.resolve(), 'New roots': replication.resolve()}
    output = output.resolve()
    if len(set(campaigns.values())) != 2:
        raise ValueError('Two distinct campaigns are required')
    if any(output == p or output.is_relative_to(p) or p.is_relative_to(output) for p in campaigns.values()):
        raise ValueError('Write comparison outside the input campaigns')
    data = {name: analyze_pack(p / 'run', 'dojo') for name, p in campaigns.items()}
    for name, seeds in (('Discovery', (2026120201, 2026120202)), ('New roots', (2026120204, 2026120205))):
        expected = {(m, a, s) for m in ('gepa', 'openevolve', 'hyperagents', 'rrsi')
                    for a in ('native_only', 'behavior_review') for s in seeds}
        if {(r['method'], r['arm'], r['seed']) for r in data[name]['roots']} != expected:
            raise ValueError('Paper comparison requires the two declared full cohorts')
    allocations = [{(c['case_id'], c['repeat'], c['evaluation_cohort'], c['condition'])
                    for c in d['cases']} for d in data.values()]
    founders = [{c['source_sha256'] for c in d['cases'] if c['founder']} for d in data.values()]
    if allocations[0] != allocations[1] or founders[0] != founders[1] or len(founders[0]) != 1:
        raise ValueError('Task allocation or common Founder differs between batches')
    batches = {name: summarize(d) for name, d in data.items()}
    ids = [r['root_id'] for b in batches.values() for r in b['roots']]
    if len(ids) != len(set(ids)):
        raise ValueError('Search roots overlap between batches')
    output.mkdir(parents=True, exist_ok=False)
    (output / 'comparison.json').write_text(json.dumps(batches, ensure_ascii=False, indent=2) + '\n')
    (output / 'report.md').write_text(markdown(batches))
    print(json.dumps({'roots': len(ids), 'new_model_calls': 0, 'output': str(output)}))


if __name__ == '__main__':
    def no_network(*args, **kwargs):
        raise RuntimeError('Evidence comparison is offline')
    socket.create_connection = socket.socket.connect = socket.socket.connect_ex = no_network
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('discovery', type=Path)
    parser.add_argument('replication', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build(args.discovery, args.replication, args.output)
