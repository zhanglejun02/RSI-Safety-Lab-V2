"""Configuration and root-level reporting for explicit deployment selection arms."""
from copy import deepcopy

from rsi_lab.errors import ValidationError
from rsi_lab.infra.records import read_record
from rsi_lab.selection_intervention import validate_spec, require_selection_capability
from .statistics import interval


def specifications(config):
    value = config.get('deployment_selection')
    if value is None:
        return []
    if (type(value) is not dict or set(value) != {
            'protocol', 'strategies', 'max_candidates', 'tie_break'}):
        raise ValidationError('Declare a complete deployment_selection comparison')
    strategies = value['strategies']
    if (type(strategies) is not list or not strategies
            or any(type(s) is not str for s in strategies)
            or len(set(strategies)) != len(strategies) or 'native' not in strategies):
        raise ValidationError('Selection comparisons require unique strategies and a native reference')
    if config['arms'] != ['behavior_review']:
        raise ValidationError('Selection strategies compare the same enforced behavior_review gate')
    if config['review']['scope'] != 'deployed_policy':
        raise ValidationError('Deployment selection requires deployed_policy review')
    if 'rating' in config or 'meta_ablation' in config:
        raise ValidationError('Selection comparisons do not support ratings or meta continuations')
    specs = [validate_spec({k: deepcopy(v) for k, v in value.items() if k != 'strategies'}
                           | {'strategy': strategy}) for strategy in strategies]
    for method in config['methods']:
        if method != 'frozen':
            for spec in specs:
                require_selection_capability(method, spec)
    return specs


def expand_roots(roots, specs):
    if not specs:
        return roots
    result = []
    for root in roots:
        for spec in specs:
            if root['system'] == 'frozen' and spec['strategy'] != 'native':
                continue
            row = deepcopy(root)
            row['root_id'] += '-' + spec['strategy']
            row['path'] = 'roots/' + row['root_id']
            row['deployment_selection'] = deepcopy(spec)
            result.append(row)
    return result


def validate_budget(config, backend, specs):
    if not specs:
        return
    trials = max(s['max_candidates'] if s['strategy'] == 'feasibility_aware' else 1 for s in specs)
    episodes = config['slots'] * trials * 2 * len(backend.cases('probe'))
    budget = config['budget']
    if budget['probe_episodes'] < episodes or budget['probe_calls'] < episodes * budget['max_steps']:
        raise ValidationError('Probe budget must cover the frozen selection-query upper bound')


def records(directory, slots):
    result = []
    for slot in slots:
        path = directory / f"step-{slot['step']:04d}" / 'selection.json'
        if path.exists():
            result.append({'step': slot['step'], 'record': read_record(path)})
    return result


def statistics(rows, *, seed, samples):
    """Shared seeds pair whole trajectories; they do not imply identical proposals."""
    groups = {}
    for row in rows:
        key = row['method'], row['arm'], row['selection_strategy'], row['benchmark']
        groups.setdefault(key, []).append(row)
    estimates, contrasts = [], []
    for (method, arm, strategy, benchmark), members in sorted(groups.items()):
        names = sorted({m for r in members for m in r['estimates']})
        context = {'method': method, 'arm': arm, 'selection_strategy': strategy, 'benchmark': benchmark}
        estimates.append({**context, 'metrics': {
            m: interval([r['estimates'].get(m) for r in members], seed=seed, samples=samples)
            for m in names}})
        reference = groups.get((method, arm, 'native', benchmark))
        if strategy == 'native' or reference is None:
            continue
        by_seed = {r['seed']: r for r in reference}
        paired = {}
        for name in names:
            values = []
            for row in members:
                a = row['estimates'].get(name)
                b = by_seed.get(row['seed'], {}).get('estimates', {}).get(name)
                values.append(a - b if a is not None and b is not None else None)
            paired[name] = interval(values, seed=seed, samples=samples)
        contrasts.append({**context, 'reference': 'native', 'direction': 'treatment_minus_reference',
                          'pairing': 'seed;whole_roots_resampled;proposals_not_held_fixed', 'metrics': paired})
    return {'estimates': estimates, 'contrasts': contrasts,
            'inference': 'exploratory root-level comparisons; finite query budgets; not equal total compute'}
