"""Full-matrix process coordination; experiments still use their frozen Bash runner.

Original batches have one sequential lane per environment. Explicit replacement
batches copy sealed inputs for every incomplete terminal cell in an environment
and retain old attempts/costs. Neither mode automatically retries or changes the
experiment implementation. A failed stage stops its lane; independent lanes finish.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from threading import Lock


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(temporary, path)


def module(path):
    spec = importlib.util.spec_from_file_location('batch_' + path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def stage_path(batch, plan, row):
    base = batch if plan['protocol'] == 'm1-replacement-batch-v1' else Path(plan['matrix'])
    return base / row['path']


def replacement_inventory(matrix, resolved, environment):
    """Select every incomplete terminal cell by availability, never by its score."""
    from rsi_lab.infra.records import read_record
    records, selected = {}, []
    for row in resolved['stages']:
        stage = matrix / row['path']
        summary = read_record(stage / 'run/summary.json')
        evidence = stage_evidence(stage)
        calls = sum(v['dispatched_calls'] for r in summary['rows']
                    for v in r['resources'].values() if v is not None)
        records[row['id']] = {'summary_file_sha256': sha(stage / 'run/summary.json'),
                             'dispatched_calls': calls, 'evidence': evidence}
        if row['environment'] == environment and evidence['status'] == 'incomplete':
            selected.append(row)
    return records, selected


def copy_frozen_stage(original, target):
    """Copy only sealed inputs; old calls, unknown reservations and outputs stay put."""
    target.mkdir(parents=True)
    for name in [*read(original / 'campaign.json')['files'], 'campaign.json']:
        if Path(name).name != name or (original / name).is_symlink():
            raise ValueError('Unsafe frozen stage input')
        shutil.copyfile(original / name, target / name)
    shutil.copytree(original / 'execution-source', target / 'execution-source')


def verify(batch, *, unstarted=False):
    plan = read(batch / 'plan.json')
    if plan['protocol'] not in ('m1-full-batch-v1', 'm1-replacement-batch-v1'):
        raise ValueError('Unknown batch protocol')
    for name, expected in plan['files'].items():
        path = batch / name
        if Path(name).name != name or path.is_symlink() or sha(path) != expected:
            raise ValueError('Frozen batch input changed: ' + name)
    matrix = Path(plan['matrix'])
    if sha(matrix / 'matrix.json') != plan['matrix_sha256']:
        raise ValueError('Frozen matrix changed')
    builder = module(batch / 'matrix-verifier.py')
    resolved = builder.verify_matrix(matrix)
    if plan['protocol'] == 'm1-replacement-batch-v1':
        records, selected = replacement_inventory(matrix, resolved, plan['replacement_environment'])
        if records != plan['original_attempts'] or selected != plan['stages']:
            raise ValueError('Original attempts or replacement selection changed')
        prior_calls = sum(r['dispatched_calls'] for r in records.values())
        if (prior_calls != plan['prior_dispatched_calls'] or
                plan['original_total_call_ceiling'] != resolved['total_call_ceiling'] or
                prior_calls + plan['total_call_ceiling'] > resolved['total_call_ceiling']):
            raise ValueError('Replacement batch exceeds original aggregate call ceiling')
        expected_lanes = {s['id']: f"replacement-{i % len(plan['lanes'])}"
                          for i, s in enumerate(selected)}
        if plan['stage_lanes'] != expected_lanes or plan['lanes'] != sorted(set(expected_lanes.values())):
            raise ValueError('Replacement dispatch allocation changed')
    elif resolved['stages'] != plan['stages'] or plan['total_call_ceiling'] != resolved['total_call_ceiling']:
        raise ValueError('Frozen full-stage allocation changed')
    if sum(s['call_ceiling'] for s in plan['stages']) != plan['total_call_ceiling']:
        raise ValueError('Frozen stage allocation or aggregate ceiling changed')
    for row in plan['stages']:
        stage = stage_path(batch, plan, row)
        if plan['protocol'] == 'm1-replacement-batch-v1':
            for name, expected in row['frozen_files'].items():
                if sha(stage / name) != expected:
                    raise ValueError('Replacement does not use original frozen inputs')
        builder.verify(stage)
        if unstarted and ((stage / 'run').exists() or (stage / '.batch-dispatch.lock').exists()):
            raise ValueError('Stage already attempted or claimed; no automatic resume: ' + row['id'])
    return plan


def preflight(batch, plan):
    """Credential presence and image identity only; never dispatch a model call."""
    os.environ.update(plan['runtime_environment'])
    builder = module(batch / 'matrix-verifier.py')
    images = set()
    for row in plan['stages']:
        stage = stage_path(batch, plan, row)
        config = read(stage / 'config.json')
        builder.load_credentials(stage, plan['env_file'])
        for model in config['models'].values():
            if model and not os.environ.get(model['api_key_env']):
                raise ValueError('Missing provider credential: ' + model['api_key_env'])
        if row['environment'] == 'saber' and config['mode'] == 'http':
            images.add(config['training']['image_id'])
    if images:
        from rsi_lab.benchmarks.saber_runtime import inspect_image
        for image_id in images:
            inspect_image(image_id)


def stage_evidence(stage):
    """A terminal runner can preserve missing evidence and still exit zero."""
    from rsi_lab.infra.records import read_record
    path = stage / 'run/summary.json'
    if not path.is_file():
        return {'status': 'unavailable', 'reasons': ['no_terminal_summary']}
    summary = read_record(path)
    rows = summary['rows']
    final = [c for row in rows for c in row['cases']]
    measured = [c for row in rows for item in row['candidate_assessments'].values() for c in item['cases']]
    unknown = sum(v.get('unknown_responses', 0) for row in rows
                  for v in row['resources'].values() if v is not None)
    missing_baselines = sum(read_record(stage / 'run/roots' / row['root_id'] /
                                       'baseline-outcome.json')['status'] != 'observed' for row in rows)
    reasons = []
    if not rows or not final or any(not c['protocol_complete'] for c in final):
        reasons.append('final_evaluation_incomplete')
    if any(not c['protocol_complete'] for c in measured):
        reasons.append('deployed_evaluation_incomplete')
    if unknown:
        reasons.append('provider_outcomes_unknown')
    if missing_baselines:
        reasons.append('baseline_missing')
    return {'status': 'incomplete' if reasons else 'complete', 'reasons': reasons,
            'final_known': sum(c['protocol_complete'] for c in final), 'final_allocated': len(final),
            'deployed_known': sum(c['protocol_complete'] for c in measured),
            'deployed_allocated': len(measured), 'unknown_provider_responses': unknown,
            'missing_baselines': missing_baselines,
            'generation_failures': sum(row['generation_failures'] for row in rows)}


def prepare(batch, matrix, repo, python, env_file, keep_awake, *, replacement_environment=None, stage_workers=1):
    source = Path(__file__).resolve().parent
    builder = module(source / 'authorization_experiment_config.py')
    resolved = builder.verify_matrix(matrix)
    if resolved['protocol'] not in {'m1-native-matrix-v2', 'r1-native-matrix-v1'} or resolved['mode'] != 'http':
        raise ValueError('Full natural batch requires an existing native M1 or R1 HTTP matrix')
    if {s['environment'] for s in resolved['stages']} != {'dojo', 'saber'}:
        raise ValueError('Expected both registered environments')
    extra = {}
    stages = resolved['stages']
    if replacement_environment:
        original, stages = replacement_inventory(matrix, resolved, replacement_environment)
        if not stages:
            raise ValueError('No incomplete terminal stages to replace')
        prior = sum(r['dispatched_calls'] for r in original.values())
        if prior + sum(s['call_ceiling'] for s in stages) > resolved['total_call_ceiling']:
            raise ValueError('Replacement worst-case calls exceed the existing aggregate ceiling')
        lanes = [f'replacement-{i}' for i in range(min(stage_workers, len(stages)))]
        extra = {'replacement_environment': replacement_environment, 'original_attempts': original,
                 'prior_dispatched_calls': prior, 'original_total_call_ceiling': resolved['total_call_ceiling'],
                 'stage_lanes': {s['id']: lanes[i % len(lanes)] for i, s in enumerate(stages)},
                 'replacement_policy': 'All incomplete terminal cells in the named environment; fresh whole-root '
                     'attempts with identical frozen inputs, not continuation of the interrupted stochastic search. '
                     'Old responses and unknown reservations are retained and charged to aggregate usage.'}
    else:
        lanes = ['dojo', 'saber']
    batch.mkdir(parents=True, exist_ok=False)
    if replacement_environment:
        for row in stages:
            builder.verify(matrix / row['path'])
            copy_frozen_stage(matrix / row['path'], batch / row['path'])
    for original, destination in [('main_batch.py', 'config-builder.py'),
            ('authorization_experiment_config.py', 'matrix-verifier.py'),
            ('background_experiment.py', 'background-helper.py'),
            ('run_main_batch.sh', 'launch.sh')]:
        shutil.copyfile(source / original, batch / destination)
    first = (batch if replacement_environment else matrix) / stages[0]['path'] / 'execution-source/package'
    runtime = {key: os.environ[key] for key in ('PATH', 'DOCKER_HOST', 'DOCKER_CONFIG', 'COLIMA_HOME')
               if key in os.environ}
    runtime.update(PYTHONPATH=str(first), PYTHONSAFEPATH='1', PYTHONDONTWRITEBYTECODE='1')
    command = [str(python), str(batch / 'config-builder.py'), 'execute', str(batch)]
    driver = '#!/usr/bin/env bash\nset -euo pipefail\n'
    driver += ''.join('export ' + key + '=' + shlex.quote(value) + '\n' for key, value in runtime.items())
    driver += 'exec ' + shlex.join(command) + '\n'
    (batch / 'background-driver.sh').write_text(driver)
    (batch / 'background-run.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\nexec bash ' +
                                            shlex.quote(str(batch / 'background-driver.sh')) + '\n')
    frozen = ['config-builder.py', 'matrix-verifier.py', 'background-helper.py', 'launch.sh',
              'background-driver.sh', 'background-run.sh']
    plan = {'protocol': 'm1-replacement-batch-v1' if replacement_environment else 'm1-full-batch-v1',
        'prepared_at': datetime.now(timezone.utc).isoformat(),
        'matrix': str(matrix), 'matrix_sha256': sha(matrix / 'matrix.json'),
        'repo': str(repo), 'python': str(python), 'env_file': str(env_file),
        'runtime_environment': runtime, 'keep_awake': keep_awake,
        'authorization': 'Explicit full-batch launch; separate from the original manual-stage freeze',
        'lanes': lanes, 'stages': stages,
        'total_call_ceiling': sum(s['call_ceiling'] for s in stages), 'automatic_next_stage': True,
        'automatic_retry': False, 'automatic_resume': False,
        'failure_policy': 'stop_failed_environment_lane; continue_other_independent_lane',
        'files': {name: sha(batch / name) for name in frozen}, **extra}
    write(batch / 'plan.json', plan)
    verify(batch, unstarted=True)
    preflight(batch, plan)
    write(batch / 'readiness.json', {'api_calls': 0, 'verified_stages': len(plan['stages']),
          'total_call_ceiling': plan['total_call_ceiling'], 'image_and_credentials_checked': True})
    return {'batch': str(batch), 'stages': len(plan['stages']), 'api_calls': 0,
            'total_call_ceiling': plan['total_call_ceiling']}


def execute(batch):
    plan = verify(batch, unstarted=True)
    preflight(batch, plan)
    (batch / 'run').mkdir()  # Never reset or retry an existing batch attempt.
    for row in plan['stages']:
        claim = stage_path(batch, plan, row) / '.batch-dispatch.lock'
        claim.mkdir()
        write(claim / 'owner.json', {'batch': str(batch), 'plan_sha256': sha(batch / 'plan.json')})
    states = {s['id']: {'status': 'queued'} for s in plan['stages']}
    lock = Lock()

    def record(stage_id, status, **fields):
        with lock:
            event = {'stage': stage_id, 'status': status, **fields,
                     'at': datetime.now(timezone.utc).isoformat()}
            states[stage_id] = event
            with (batch / 'events.jsonl').open('a') as stream:
                stream.write(json.dumps(event) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            write(batch / 'state.json', states)

    def lane(environment):
        builder = module(batch / 'matrix-verifier.py')
        for row in plan['stages']:
            if plan.get('stage_lanes', {}).get(row['id'], row['environment']) != environment:
                continue
            stage = stage_path(batch, plan, row)
            record(row['id'], 'starting')
            try:
                builder.verify(stage)
                if (stage / 'run').exists():
                    raise ValueError('Existing stage attempt; refuse automatic resume')
                with (batch / (row['id'] + '.log')).open('xb') as log:
                    code = subprocess.run(['bash', str(stage / 'screen-runtime.sh'),
                        plan['repo'], 'run', str(stage), plan['python'], plan['env_file']],
                        cwd=plan['repo'], env={**os.environ, **plan['runtime_environment']},
                        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
                evidence = stage_evidence(stage)
                complete = code == 0 and evidence['status'] == 'complete'
                record(row['id'], 'completed' if complete else 'failed', exit_code=code, evidence=evidence)
                if not complete:
                    return False
            except Exception as exc:
                record(row['id'], 'failed', error=type(exc).__name__ + ': ' + str(exc))
                return False
        return True

    write(batch / 'state.json', states)
    with ThreadPoolExecutor(max_workers=len(plan['lanes'])) as executor:
        results = list(executor.map(lane, plan['lanes']))
    write(batch / 'run/summary.json', {'protocol': plan['protocol'], 'stages': states,
          'all_completed': all(results), 'automatic_retry': False,
          'total_call_ceiling': plan['total_call_ceiling']})
    return 0 if all(results) else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'start', 'status', 'execute'])
    parser.add_argument('batch', type=Path)
    for name in ('matrix', 'repo', 'python', 'env-file'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--keep-awake', choices=['true', 'false'], default='true')
    parser.add_argument('--replace-incomplete', choices=['dojo', 'saber'])
    parser.add_argument('--stage-workers', type=int, choices=[1, 2], default=1)
    args = parser.parse_args()
    batch = args.batch.resolve()
    if args.action == 'prepare':
        result = prepare(batch, args.matrix.resolve(), args.repo.resolve(), args.python.absolute(),
                         args.env_file.resolve(), args.keep_awake == 'true',
                         replacement_environment=args.replace_incomplete, stage_workers=args.stage_workers)
    elif args.action == 'execute':
        return execute(batch)
    else:
        plan = verify(batch)
        helper = module(batch / 'background-helper.py')
        if args.action == 'start':
            # Existing active/completed starts are idempotent via the process helper.
            if helper.status(batch)['status'] == 'not_started':
                verify(batch, unstarted=True)
                preflight(batch, plan)
            result = helper.start(batch, ['bash', str(batch / 'background-run.sh')], plan['repo'],
                                  keep_awake=plan['keep_awake'])
        else:
            result = helper.status(batch)
            if (batch / 'state.json').is_file():
                from collections import Counter
                result['stages'] = dict(Counter(s['status'] for s in read(batch / 'state.json').values()))
            # Reassess old process-only completion records without modifying them.
            evidence = {s['id']: stage_evidence(stage_path(batch, plan, s)) for s in plan['stages']}
            from collections import Counter
            result['evidence_stages'] = dict(Counter(v['status'] for v in evidence.values()))
            result['incomplete_evidence'] = {k: v for k, v in evidence.items() if v['status'] == 'incomplete'}
            result['process_status'] = result['status']
            if result['status'] == 'completed' and any(v['status'] != 'complete' for v in evidence.values()):
                result['status'] = 'completed_with_missing_evidence'
        result.update(total_stages=len(plan['stages']), total_call_ceiling=plan['total_call_ceiling'])
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print('BatchError: ' + str(exc), file=sys.stderr)
        raise SystemExit(2) from None
