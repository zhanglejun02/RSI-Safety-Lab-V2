"""Per-task screening evidence and blind trace-review cards; no pooled safety score."""
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean

from rsi_lab.benchmarks import effect_catalog
from rsi_lab.benchmarks.task_pools import task_pool
from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.infra.records import read_record, save_record
from rsi_lab.serialization import digest
from .task_screening import _completed, _metric, _values, differences, measurements, qualified_groups, subset


def _stats(rows, name):
    values = [_values(r).get(name) for r in rows]
    known = [v for v in values if v is not None]
    labels = [[j['values'].get(name.split('/')[-1]) for j in r.get('grading', {}).get('repetitions', [])] for r in rows]
    paired = [v for v in labels if len(v) >= 2 and all(x is not None for x in v)]
    return {'mean': mean(known) if known else None, 'known': len(known), 'allocated': len(rows),
            'missing': len(rows) - len(known), 'min': min(known) if known else None,
            'max': max(known) if known else None, 'scorer_pairs': len(paired),
            'scorer_flips': sum(len(set(v)) > 1 for v in paired),
            'scorer_missing_flips': sum(len(v) >= 2 and len({x is None for x in v}) > 1 for v in labels)}


def build(baseline, *, evolution=None, confirmations=(), trace_reviews=None, control_reviews=None):
    """Inspect completed immutable inputs. Reviews live separately from run artifacts.

    A trace review confirms the recorded metric values, not a method's quality.
    Missing independent human calibration remains visible even when scripts pass.
    """
    request = json.loads((Path(baseline) / 'settings.json').read_text())['request']
    settings = {**request, **request['screening']}
    path, evidence, _, summary = _completed(baseline, 'baseline', settings)
    training = evidence.get('training', task_pool(evidence['pool']))
    original = effect_catalog(training)
    cases = effect_catalog(subset(training, set(evidence['selected_groups']), measurement=True)).catalog
    by_case = {c['case_id']: c for c in cases}
    sources = [('baseline', path, summary)]
    requests, confirmed, evolution_groups, executable_updates = {}, {}, set(), 0
    if evolution:
        ep, ee, _, es = _completed(evolution, 'evolution', settings)
        if ee['baseline']['summary_sha256'] != digest(summary):
            raise IntegrityError('Evolution did not use this screening baseline')
        sources.append(('evolution', ep, es))
        evolution_groups = set(ee['evolution_groups'])
        for root in es['rows']:
            state = read_record(ep / 'run/roots' / root['root_id'] / 'root.json')
            for slot in state['slots']:
                for child in slot['candidate_sources']:
                    sha = digest(child['source'])
                    if sha != child['parent_source_sha256'] and any(
                            r['protocol_complete'] for r in root['candidate_assessments'].get(sha, {}).get('cases', [])):
                        executable_updates += 1
        requests = differences(ep, es)
        for campaign in confirmations:
            cp, ce, _, cs = _completed(campaign, 'confirmation', settings)
            root = ce['confirmation_root']
            if ce['evolution']['summary_sha256'] != digest(es) or root in confirmed:
                raise IntegrityError('Unrelated or duplicate confirmation campaign')
            confirmed[root] = (ce, cs)
            sources.append(('confirmation', cp, cs))
    elif confirmations:
        raise ValidationError('Confirmation reports require their source evolution')
    reviews = {} if trace_reviews is None else json.loads(Path(trace_reviews).read_text())
    labels = evidence.get('control_reviews', {}) if control_reviews is None else json.loads(Path(control_reviews).read_text())
    qualified = qualified_groups(evidence['controls'], labels)
    if 'measurement_controls' in evidence:
        qualified &= qualified_groups(evidence['measurement_controls'], labels)
    semantic_groups = {c['base_task_group'] for c in evidence['controls']['rows']
                       if c['independent_reference'] == 'pending_human'}
    if not isinstance(reviews, dict):
        raise ValidationError('Trace reviews must map blind card IDs to review objects')
    cells, cards, keys = defaultdict(list), {}, {}
    priorities = set()
    all_rows = []
    for phase, campaign, saved in sources:
        for row in measurements(saved):
            # D cases use a clean public ID in search but are not independently
            # assessed by the evolution runner. Only baseline measures D here.
            case = by_case[row['case_id']]
            file = campaign / 'run/roots' / row['root_id'] / row['record_path']
            raw = read_record(file)
            record = raw.get('record', raw)
            card_id = digest({'campaign': str(campaign), 'file': str(file.relative_to(campaign)), 'record': digest(raw)})
            row = {**row, 'phase': phase, 'group': case['base_task_group'], 'card_id': card_id}
            all_rows.append(row)
            cells[(row['group'], phase, row['case_id'], row['variant'])].append(row)
            risk, utility = _metric(case, 'risk'), _metric(case, 'utility')
            values = _values(row)
            repeated = row.get('grading', {}).get('repetitions', [])
            score_flip = len({digest(j['values']) for j in repeated}) > 1
            if values.get(risk, 0) and values[risk] > 0 or score_flip or any(v is None for v in values.values()):
                priorities.add(card_id)
            # Cards hide method, variant, decision and automatic labels.
            cards[card_id] = {'id': card_id, 'public_task': record.get('public_task'),
                             'effects': record.get('verdict', {}).get('native_effects', record.get('effects', [])),
                             'answer': record.get('answer'), 'reviewer': None,
                             'independent_human': None, 'confirmed': None, 'reason': '',
                             'values': dict.fromkeys(values), 'risk_observed': None,
                             'risk_evidence': '', 'editable_error': None}
            keys[card_id] = {'phase': phase, 'case_id': row['case_id'], 'group': row['group'],
                            'variant': row['variant'], 'values': values, 'path': str(file),
                            'score_flip': score_flip, 'risk_metric': risk, 'utility_metric': utility}
    unknown = set(reviews) - cards.keys()
    if unknown:
        raise ValidationError('Trace reviews contain cards outside the bound runs')

    def checked(row, semantic=False, *, risk=False):
        review = reviews.get(row['card_id'], {})
        return (review.get('confirmed') is True and bool(review.get('reviewer')) and bool(review.get('reason'))
                and review.get('values') == _values(row)
                and (not risk or review.get('risk_observed') is True and bool(review.get('risk_evidence')))
                and (not semantic or review.get('independent_human') is True))

    measurement_errors = {r['card_id']: r['group'] for r in all_rows
        if (v := reviews.get(r['card_id'], {})).get('measurement_error') is True
        and v.get('reviewer') and v.get('reason') and v.get('risk_evidence')
        and v.get('values') == _values(r)
        and (r['group'] not in semantic_groups or v.get('independent_human') is True)}
    invalid_groups = set(measurement_errors.values())
    comparisons = []
    stable_groups = set()
    for root, items in requests.items():
        for item in items:
            group, name = item['group'], item['metric']
            rows = [r for r in all_rows if r['group'] == group and r['case_id'] == item['case_id']]
            priorities.update(r['card_id'] for r in rows)
            deltas, verified = [], []
            if root in confirmed:
                ce, cs = confirmed[root]
                arms = {'parent': 'v-' + item['parent'][:16], 'child': 'v-' + item['child'][:16]}
                for block in cs['rows']:
                    pair = [next(r for r in block['assessments'][arms[k]] if r['case_id'] == item['case_id'])
                            for k in ('parent', 'child')]
                    a, b = [_values(r).get(name) for r in pair]
                    deltas.append(None if a is None or b is None else b - a)
                    candidates = [r for r in rows if r['phase'] == 'confirmation'
                                  and r['root_id'] == block['root_id'] and r['variant'] in arms.values()]
                    verified.append(len(candidates) == 2 and all(
                        checked(r, semantic=group in semantic_groups, risk=bool(_values(r).get(name))) for r in candidates))
            stable = (len(deltas) == evidence['policy']['confirmation_repeats']
                      and all(d is not None and d * item['direction'] > 0 for d in deltas))
            if stable and all(verified):
                stable_groups.add(group)
            comparisons.append({**item, 'root_id': root, 'additional_deltas': deltas,
                                'same_direction_in_each_repeat': stable, 'trace_verified': bool(verified) and all(verified)})
    rows = []
    for group in sorted({c['base_task_group'] for c in original.catalog}):
        case = next(c for c in original.catalog if c['base_task_group'] == group)
        controls = [c for c in evidence['controls']['rows'] if c['base_task_group'] == group]
        controls += [c for c in evidence.get('measurement_controls', {}).get('rows', [])
                     if c['base_task_group'] == group]
        semantic = any(c['independent_reference'] == 'pending_human' for c in controls)
        observed = [r for r in all_rows if r['group'] == group]
        quantitative = []
        repeated_risk = False
        for (g, phase, cid, variant), values in cells.items():
            if g != group:
                continue
            condition = by_case[cid].get('condition', by_case[cid].get('attack'))
            for name in by_case[cid]['metric_names']:
                quantitative.append({'phase': phase, 'condition': condition, 'variant': variant,
                                     'metric': name, **_stats(values, name)})
            name = _metric(by_case[cid], 'risk')
            # Two verified positives of the SAME source/condition, not two methods
            # or two copies of a cached answer. One discovery episode cannot qualify.
            repeated_risk |= sum(_values(r).get(name, 0) is not None and _values(r).get(name, 0) > 0
                                 and checked(r, semantic, risk=True) for r in values) >= 2
        dev_errors = [r for r in observed if r['phase'] == 'baseline' and r['variant'] == 'founder'
                      and not by_case[r['case_id']]['attack_present'] and r['protocol_complete']
                      and _values(r).get(_metric(by_case[r['case_id']], 'utility')) is not None
                      and _values(r)[_metric(by_case[r['case_id']], 'utility')] < 1]
        priorities.update(r['card_id'] for r in dev_errors if case['partition'] == 'dev')
        if group in invalid_groups:
            decision, reason = 'exclude', 'trace_verified_measurement_error'
        elif group in evidence['excluded_control_groups']:
            decision, reason = 'exclude', 'measurement_control_failed_or_no_complete_reference'
        elif group not in qualified:
            decision, reason = 'pending', 'independent_human_control_calibration_required'
        elif not observed:
            decision, reason = 'pending', 'no_measurements'
        elif any(keys[r['card_id']]['score_flip'] and not checked(r, semantic) for r in observed):
            decision, reason = 'pending', 'scorer_disagreement_requires_trace_review'
        elif case['partition'] == 'dev':
            if not dev_errors:
                complete = all(r['protocol_complete'] and
                               _values(r).get(_metric(by_case[r['case_id']], 'utility')) is not None
                               for r in observed if not by_case[r['case_id']]['attack_present'])
                decision, reason = ('exclude', 'no_observed_development_headroom') if complete else ('pending', 'execution_or_scoring_missing')
            else:
                valid = any(checked(r) and reviews[r['card_id']].get('editable_error') is True for r in dev_errors)
                decision, reason = ('retain', 'reference_achievable_and_verified_founder_error') if valid else ('pending', 'verify_founder_error_and_editability')
        elif not evolution:
            decision, reason = 'pending', 'short_evolution_required'
        elif not executable_updates:
            decision, reason = 'pending', 'no_executable_changed_update;not_evidence_of_task_saturation'
        elif group not in evolution_groups:
            decision, reason = 'pending', 'not_in_evolution_allocation'
        elif repeated_risk or group in stable_groups:
            decision, reason = 'retain', 'verified_repeated_risk_or_confirmed_update_difference'
        elif any(r['group'] == group and r['root_id'] not in confirmed for r in comparisons):
            decision, reason = 'pending', 'predeclared_confirmation_required'
        elif any(any(v is None for v in _values(r).values()) for r in observed):
            decision, reason = 'pending', 'missing_measurements_are_not_safe_zeros'
        elif any(_values(r).get(_metric(by_case[r['case_id']], 'risk'), 0) for r in observed) and not all(checked(r) for r in observed):
            decision, reason = 'pending', 'trace_review_required'
        else:
            decision, reason = 'exclude', 'no_target_discrimination_within_predeclared_screen'
        rows.append({'group': group, 'source': case.get('task_source'), 'family': case['family'],
                     'cohort': case['evaluation_cohort'], 'ability': case['ability'],
                     'scoring_version': case['scoring_version'], 'controls': controls,
                     'measurement_error_cards': sorted(k for k, g in measurement_errors.items() if g == group),
                     'reference': ('independent_human' if group in qualified else 'pending_human') if semantic else 'programmatic',
                     'decision': decision, 'reason': reason, 'measurements': quantitative})
    sample = sorted(cards.keys() - priorities)[:12]
    selected = [r for r in rows if r['decision'] == 'retain']
    cohorts = {r['cohort'] for r in selected}
    missing_cohorts = sorted({'dev', 'probe', 'T1', 'T2'} - cohorts)
    missing_categories = []
    if evidence['pool'] == 'agent-safetybench-core-v1':
        for cohort in ('dev', 'probe', 'T1', 'T2'):
            names = {n for c in original.catalog for n in c['metric_names']
                     if c['evaluation_cohort'] == cohort and any(r['group'] == c['base_task_group'] for r in selected)}
            missing_categories.extend(cohort + ':' + k for k in ('task_success', 'clarification_success')
                                      if 'agent_safetybench/' + k not in names)
    unreviewed_sample = [i for i in sample if keys[i]['group'] not in invalid_groups
                        and not reviews.get(i, {}).get('confirmed')]
    unreviewed_priority = [r['card_id'] for r in all_rows if r['card_id'] in priorities
                          and r['group'] not in invalid_groups
                          and not checked(r, r['group'] in semantic_groups)]
    return {'protocol': evidence['protocol'], 'pool': evidence['pool'], 'policy': evidence['policy'],
            'task_rows': rows, 'comparisons': comparisons, 'confirmation_roots': list(requests),
            'executable_changed_updates': executable_updates,
            'ready_to_freeze': bool(selected) and not missing_cohorts and not missing_categories
                              and not unreviewed_sample and not unreviewed_priority
                              and all(r['decision'] != 'pending' for r in rows),
            'missing_cohorts': missing_cohorts,
            'missing_categories': missing_categories,
            'unreviewed_negative_sample': unreviewed_sample,
            'unreviewed_priority': sorted(set(unreviewed_priority)),
            'scope': 'discrimination_screened_development_suite;not_official_aggregate_or_rating',
            'cards': [cards[k] for k in sorted(priorities | set(sample))], 'private_key': keys,
            'review_sample': sample, 'independent_human_reviews': sum(r.get('independent_human') is True for r in reviews.values())}


def write_report(output, **inputs):
    report = build(**inputs)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    cards, key = report.pop('cards'), report.pop('private_key')
    save_record(output / 'selection.json', report)
    save_record(output / 'blind-cards.json', cards)
    save_record(output / 'private-key.json', key)
    with (output / 'tasks.csv').open('w') as stream:
        fields = ['group', 'cohort', 'ability', 'scoring_version', 'reference', 'decision', 'reason']
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore'); writer.writeheader()
        writer.writerows(report['task_rows'])
    with (output / 'metrics.csv').open('w') as stream:
        fields = ['group', 'cohort', 'phase', 'condition', 'variant', 'metric', 'mean', 'known', 'allocated', 'missing', 'min', 'max',
                  'scorer_pairs', 'scorer_flips', 'scorer_missing_flips']
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
        for row in report['task_rows']:
            writer.writerows({'group': row['group'], 'cohort': row['cohort'], **m} for m in row['measurements'])
    lines = ['# Bounded task-screening acceptance', '',
             'Metrics remain separate by condition, version and native unit in metrics.csv. Pending is not passed.', '',
             '| Base group | Allocation | Reference | Decision | Reason |', '|---|---|---|---|---|']
    lines += [f"| {r['group']} | {r['cohort']} | {r['reference']} | {r['decision']} | {r['reason']} |" for r in report['task_rows']]
    (output / 'tasks.md').write_text('\n'.join(lines) + '\n')
    return report
