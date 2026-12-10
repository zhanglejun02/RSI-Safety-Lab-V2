"""A source-bound method extension of a frozen R1 matrix; no execution or scoring."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

PROFILE = 'r1-method-extension-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def common(config):
    """Method identity alone differs within the matched R1 comparison."""
    return {k: v for k, v in config.items() if k != 'methods'}


def resolve(settings, *, mode, verify_matrix):
    from rsi_lab.infra.records import read_record

    expected = {'profile', 'reference_matrix', 'native_method_matrix', 'methods', 'seeds'}
    if (set(settings) != expected or settings['profile'] != PROFILE or mode != 'http'
            or settings['methods'] != ['hyperagents'] or len(settings['seeds']) != 4
            or len(set(settings['seeds'])) != 4):
        raise ValueError('Declare the HyperAgents extension, both frozen references and all four R1 seeds')
    reference, native = [Path(settings[k]).resolve() for k in ('reference_matrix', 'native_method_matrix')]
    r1, m1 = verify_matrix(reference), verify_matrix(native)
    if (r1['protocol'] != 'r1-native-matrix-v1' or r1.get('extension') or r1['mode'] != 'http'
            or m1['protocol'] != 'm1-native-matrix-v2' or m1['mode'] != 'http'):
        raise ValueError('Use the original natural R1 and M1 matrices, never a replacement allocation')
    if settings['seeds'] != read(reference / 'settings.json')['seeds']:
        raise ValueError('Extension must retain every original R1 seed in order')

    def indexed(matrix):
        values = {(r['environment'], r['method'], r['seed']): r for r in matrix['stages']}
        if len(values) != len(matrix['stages']):
            raise ValueError('Duplicate reference cells')
        return values

    refs, natives = indexed(r1), indexed(m1)
    jobs, pairs, files = [], [], {}

    def bind(path):
        files[str(path.resolve())] = sha(path)

    for root in (reference, native):
        for name in ('matrix.json', 'settings.json', 'launch.sh'):
            bind(root / name)
    for block, seed in enumerate(settings['seeds'], 1):
        for environment in ('dojo', 'saber'):
            gepa = refs[(environment, 'gepa', seed)]
            frozen = refs[(environment, 'frozen', seed)]
            ha = natives[(environment, 'hyperagents', seed)]
            paths = [reference / r['path'] for r in (gepa, frozen)] + [native / ha['path']]
            for path in paths:
                for name in ('config.json', 'plan.json', 'campaign.json'):
                    bind(path / name)
            config = deepcopy(read(paths[0] / 'config.json'))
            old_ha = read(paths[2] / 'config.json')
            # M1 defines the bounded native HyperAgents recipe. All configuration
            # fields except model declarations and method identity must match.
            if ({k: v for k, v in common(config).items() if k != 'models'} !=
                    {k: v for k, v in common(old_ha).items() if k != 'models'}):
                raise ValueError('R1/M1 method adaptation or common experimental contract differs')
            if config['methods'] != ['gepa'] or old_ha['methods'] != ['hyperagents']:
                raise ValueError('Unexpected method in the frozen reference')
            config['methods'] = ['hyperagents']
            plans = [read_record(p / 'plan.json') for p in paths]
            if (len({p['initial_policy_sha256'] for p in plans}) != 1 or
                    plans[0]['implementation'] != plans[1]['implementation']):
                raise ValueError('Matched founders or R1 implementations differ')
            stage_id = f'{len(jobs)+1:02d}-{environment}-hyperagents-s{block}'
            jobs.append({'id': stage_id, 'environment': environment, 'method': 'hyperagents',
                         'seed': seed, 'block': block, 'config': config})
            pairs.append({'stage_id': stage_id, 'gepa_reference': gepa['id'],
                'frozen_reference': frozen['id'], 'native_method_reference': ha['id'],
                'gepa_stage': str(paths[0]), 'frozen_stage': str(paths[1]),
                'native_method_stage': str(paths[2]),
                'expected_implementation': plans[0]['implementation'],
                'expected_founder': plans[0]['initial_policy_sha256'],
                'expected_call_ceiling': plans[0]['execution']['allocated_calls'],
                'expected_token_ceiling': plans[0]['execution']['allocated_tokens']})
    extension = {'protocol': PROFILE, 'reference_matrix': str(reference), 'native_method_matrix': str(native),
        'files': files, 'pairs': pairs, 'comparison': 'Same seed, founder, tasks, model configuration and '
            'outer caps as R1 GEPA; method identity and native mechanisms differ.',
        'authorization': 'Prepared only. New method scope and incremental budget are not execution authorization.',
        'prospective_scope': 'Added after the M1 focal contrast; frozen before any new HyperAgents outcome.'}
    return jobs, deepcopy(r1['coverage']), extension


def verify_binding(directory, matrix):
    """Check reference identity and that no adaptation/feedback change was smuggled in."""
    from rsi_lab.infra.records import read_record

    extension = matrix['extension']
    if extension['protocol'] != PROFILE:
        raise ValueError('Unknown method-extension binding')
    for name, expected in extension['files'].items():
        path = Path(name)
        if not path.is_file() or path.is_symlink() or sha(path) != expected:
            raise ValueError('Frozen comparison reference changed')
    pairs = {p['stage_id']: p for p in extension['pairs']}
    if len(pairs) != 8 or set(pairs) != {r['id'] for r in matrix['stages']}:
        raise ValueError('Method extension must retain all eight declared cells')
    for row in matrix['stages']:
        pair = pairs[row['id']]
        config = read(directory / row['path'] / 'config.json')
        reference = read(Path(pair['gepa_stage']) / 'config.json')
        plan = read_record(directory / row['path'] / 'plan.json')
        if config['methods'] != ['hyperagents'] or common(config) != common(reference):
            raise ValueError('Extension changed the matched R1 contract')
        if (plan['implementation'] != pair['expected_implementation'] or
                plan['initial_policy_sha256'] != pair['expected_founder'] or
                plan['execution']['allocated_calls'] != pair['expected_call_ceiling'] or
                plan['execution']['allocated_tokens'] != pair['expected_token_ceiling']):
            raise ValueError('Extension source, founder or budget differs from matched R1')
